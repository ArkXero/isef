"""Isolated CT evaluation of subscription CLI models on MedSG-Bench."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import fcntl
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import random
import re
import signal
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'agent_benchmark'))
import benchmark  # noqa: E402
from worker import FORMAT  # noqa: E402

HOME = Path(os.environ.get('ISEF_CT_HOME', Path.home() / 'Library/Application Support/ISEF/ct_benchmark')).resolve()
SECRETS = Path(os.environ.get('ISEF_CT_SECRETS', Path.home() / '.config/isef-ct')).resolve()
IMAGE = 'isef-ct-agent:local'
CASES = ROOT / 'cases.json'
LOCK = ROOT / 'lock.json'
CATALOG = ROOT / 'catalog.json'
CODE = ['ct.py', 'agent.py', 'proxy.py', 'mock.py', 'Dockerfile', '../agent_benchmark/benchmark.py',
        '../agent_benchmark/worker.py', '../agent_benchmark/sources.json']
CT_TASKS = range(1, 7)
PROVIDERS = ('claude', 'codex')
SMOKE_CASE = (1, 0)
BOX = re.compile(r'<\|box_start\|>\((\d+),(\d+)\),\((\d+),(\d+)\)<\|box_end\|>')
BOX_NOTE = '\nThe box given in the question is [x1,y1,x2,y2] on the same 0 to 1000 scale, relative to the first image.'
CATALOG_EDITS = {
    'tool_mode': 'direct', 'shell_type': 'disabled', 'apply_patch_tool_type': None,
    'experimental_supported_tools': [], 'supports_search_tool': False, 'multi_agent_version': 'disabled',
    'defer_environment_context': False, 'pathless_host_skills': False,
}
LIMIT = re.compile(r'usage limit|rate limit|hit your .{0,30}limit|limit reached|too many requests|\b429\b', re.I)
CLAUDE_SYSTEM_EVENTS = {'init', 'thinking_tokens', 'api_retry', 'status', 'ui_invalidate'}
# Claude Code adds one fixed environment note: empty container folder, platform, date and model name.
CLAUDE_NOTE = '340cd1eecece10a48078b79ff825aa8fcda6399ad2d32fde0b9873a6b3e2d7ae'
REQUEST_KEYS = {
    'codex': {'model', 'instructions', 'input', 'stream', 'tool_choice', 'parallel_tool_calls', 'reasoning', 'store', 'include',
              'prompt_cache_key', 'text', 'client_metadata', 'service_tier', 'access_programs'},
    'claude': {'model', 'messages', 'system', 'tools', 'metadata', 'max_tokens', 'thinking', 'context_management',
               'output_config', 'stream'},
}
CODEX_ITEMS = {'agent_message', 'reasoning'}
STOP = threading.Event()


class Paused(Exception):
    pass


def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def load_config():
    return json.loads((ROOT / 'config.json').read_text())


# Cases and prompt

def image_names(row):
    return [benchmark.image_name(path) for path in row['images']]


def volume_id(name):
    """Group slices of one scan. Release names spell the same volume several ways."""
    dataset, rest = name.split('_CT_', 1)
    dataset = {'1K': 'AbdomenCT1K'}.get(dataset, dataset)
    rest = re.sub(r'^.*?npy_imgs_(ori_)?', '', rest).removesuffix('.png')
    if rest.startswith('ct_00--'):
        rest = rest.split('--')[-2]
    else:
        rest = re.sub(r'_(sliceid_\d+|top|front|side|\d+)$', '', rest.removeprefix('casenum_'))
    rest = re.sub(r'^(case|amos|word|segrap|patient|verse|volume)[_-]?(?=\d)', '', rest, flags=re.I)
    return f"{dataset}:{rest.lstrip('0') or '0'}"


def select(test):
    """(task, row index, row) for Tasks 1-6 whose image names all satisfy the test."""
    return [(task, index, row) for task in CT_TASKS for index, row in enumerate(benchmark.load_rows(task))
            if all(test(name) for name in image_names(row))]


def build_case(row, archive, members):
    case = benchmark.agent_input(row, archive, members)
    images = [url.split(',', 1)[1] for url in case['images']]
    width, height = struct.unpack('>II', base64.b64decode(images[0][:64])[16:24])

    def rescale(match):
        scaled = [min(1000, round(int(value) / size * 1000)) for value, size in zip(match.groups(), (width, height) * 2)]
        return json.dumps(scaled, separators=(',', ':'))

    question, count = BOX.subn(rescale, case['question'])
    if '<|' in question:
        raise ValueError('Unrecognized model-specific token in a question')
    return {'prompt': question + (BOX_NOTE if count else '') + FORMAT, 'images': images}


def load_cases(entries):
    """Yield (entry, row, case) in order, checking each case against its recorded hash."""
    rows, archives = {}, {}
    try:
        for entry in entries:
            task = entry['task']
            if task not in rows:
                rows[task] = benchmark.load_rows(task)
                archive = zipfile.ZipFile(benchmark.ASSETS / 'medsg' / f'Task{task}.zip')
                archives[task] = (archive, benchmark.image_members(archive, task))
            row = rows[task][entry['row']]
            case = build_case(row, *archives[task])
            if entry.get('sha256') not in (None, digest(case)):
                raise ValueError(f"Case {entry['id']} no longer matches cases.json")
            yield entry, row, case
    finally:
        for archive, _ in archives.values():
            archive.close()


def make_entries(selected):
    entries = [{'id': f't{task}r{index}', 'task': task, 'row': index, 'volume': volume_id(image_names(row)[0])
                if '_CT_' in row['images'][0] else None} for task, index, row in selected]
    for entry, _, case in load_cases(entries):
        entry['sha256'] = digest(case)
    return entries


def build_manifest(config):
    selected = select(lambda name: '_CT_' in name)
    entries = make_entries([item for item in selected if item[:2] != SMOKE_CASE])
    random.Random(config['seed']).shuffle(entries)
    for position, entry in enumerate(entries):
        entry['block'] = position // config['block_size'] + 1
    groups = {}
    for entry in entries:
        groups.setdefault(entry['sha256'], []).append(entry['id'])
    return {'selection': "Tasks 1-6 where every image name contains '_CT_', except the exposed smoke case t1r0",
            'count': len(entries), 'volumes': len({entry['volume'] for entry in entries}),
            'exact_duplicate_inputs': [ids for ids in groups.values() if len(ids) > 1], 'cases': entries}


def sample_entries(config):
    """Ten MRI cases across Tasks 1-6. No CT case is spent on pipeline checks."""
    selected = select(lambda name: '_MRI_' in name)
    pick = random.Random(config['seed'])
    by_task = {task: [item for item in selected if item[0] == task] for task in CT_TASKS}
    chosen = [item for task in CT_TASKS for item in pick.sample(by_task[task], 2 if task <= 4 else 1)]
    return [{**entry, 'block': 1} for entry in make_entries(chosen)]


# Containers

def docker(*args, **kwargs):
    return subprocess.run(['docker', *args], check=True, capture_output=True, text=True, timeout=60, **kwargs).stdout.strip()


@lru_cache
def image_contents(_image_id):
    code = ('import glob,hashlib,json;print(json.dumps({p:hashlib.file_digest(open(p,"rb"),"sha256").hexdigest() for p in '
            '["/usr/local/bin/codex","/usr/local/bin/claude",*sorted(glob.glob("/opt/ct/*.py"))]}))')
    return json.loads(docker('run', '--rm', '--pull=never', '--network', 'none', IMAGE, '-c', code))


def image_hashes():
    """Hash the programs inside the image. Image IDs differ between machines even when these match."""
    return image_contents(docker('image', 'inspect', IMAGE, '--format', '{{.Id}}'))


@contextmanager
def private_network(role, command, egress, extra=()):
    """Internal network holding one helper container. Only that helper can get a route out."""
    name = f'isef-ct-{role}-{uuid.uuid4().hex[:8]}'
    docker('network', 'create', '--internal', name)
    try:
        docker('run', '-d', '--pull=never', '--name', name, '--network', name, '--network-alias',
               'proxy' if egress else 'mock', '--read-only', '--cap-drop', 'ALL', '--security-opt',
               'no-new-privileges', '--pids-limit', '256', '--memory', '512m', *extra, IMAGE, *command)
        if egress:
            docker('network', 'connect', 'bridge', name)
        for _ in range(50):
            check = subprocess.run(['docker', 'exec', name, 'python3', '-c', 'import socket;socket.create_connection'
                                    f"(('127.0.0.1',{3128 if egress else 8080}),1)"], capture_output=True)
            if check.returncode == 0:
                break
            time.sleep(0.1)
        else:
            raise RuntimeError(f'{role} helper did not start')
        yield name
    finally:
        subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
        subprocess.run(['docker', 'network', 'rm', name], capture_output=True)


def proxy_network(config, provider):
    return private_network(provider, ['/opt/ct/proxy.py', *config['allowed_hosts'][provider]], True)


def require_private(path):
    if not path.is_file():
        raise ValueError(f'Missing benchmark login: {path}. See ct_benchmark/README.md.')
    if path.stat().st_mode & 0o077 or path.parent.stat().st_mode & 0o077:
        raise ValueError(f'{path} and its folder must be private (chmod 600 and 700); it was not read')
    return path


def container(request, network, provider=None):
    """Send one request to a fresh container. The credential is the only host mount."""
    name = f'isef-ct-agent-{uuid.uuid4().hex[:12]}'
    command = ['docker', 'run', '--rm', '--pull=never', '-i', '--name', name, '--network', network, '--read-only',
               '--tmpfs', '/work:rw,nosuid,nodev,size=512m,mode=0700,uid=65534,gid=65534',
               '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--pids-limit', '256', '--memory', '4g',
               '--user', '65534:65534', '--env', 'HTTP_PROXY=', '--env', 'http_proxy=', '--env', 'ALL_PROXY=',
               '--env', 'all_proxy=']
    if provider:
        command += ['--env', 'HTTPS_PROXY=http://proxy:3128', '--env', 'https_proxy=http://proxy:3128']
    if provider == 'claude':
        command += ['--mount', f"type=bind,src={require_private(SECRETS / 'claude_token')},dst=/run/ct/claude_token,readonly"]
    elif provider == 'codex':
        # Codex rotates its login, so this folder must be writable.
        folder = require_private(SECRETS / 'codex/auth.json').parent
        command += ['--mount', f'type=bind,src={folder},dst=/run/ct/codex']
    # A new session keeps Ctrl-C from killing a request that has already been sent.
    process = subprocess.Popen([*command, IMAGE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, start_new_session=True)
    try:
        stdout, stderr = process.communicate(json.dumps(request) + '\n', timeout=request.get('timeout', 60) + 60)
    except subprocess.TimeoutExpired:
        subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
        process.communicate()
        return {'returncode': None, 'timed_out': True, 'stdout': '', 'stderr': 'container timeout', 'seconds': None}
    if process.returncode:
        raise RuntimeError(f'Agent container failed: {stderr[-1500:]}')
    return json.loads(stdout)


def make_request(config, model, effort, case, mock=None):
    request = {'provider': model['provider'], 'model': model['name'], 'effort': effort, 'system': config['system_prompt'],
               'prompt': case['prompt'], 'images': case['images'], 'timeout': config['timeout_seconds'], 'mock': mock}
    if model['provider'] == 'codex':
        entries = json.loads(CATALOG.read_text())['models']
        request['catalog'] = {'models': [entry for entry in entries if entry['slug'] == model['name']]}
    return request


# Reading CLI output

def json_lines(text):
    events = [json.loads(line) for line in text.splitlines() if line.strip()]
    if not all(isinstance(event, dict) for event in events):
        raise ValueError('CLI output is not a stream of JSON objects')
    return events


def read_claude(events, model):
    text, usage, returned, breach, errors = None, None, set(), None, []
    for event in events:
        kind = event.get('type')
        if kind == 'system':
            if event.get('subtype') not in CLAUDE_SYSTEM_EVENTS:
                breach = breach or f"unexpected system event {event.get('subtype')}"
            if event.get('subtype') == 'init' and (event.get('tools') or event.get('mcp_servers')):
                breach = breach or 'tools were available'
        elif kind == 'assistant':
            message = event['message']
            if message.get('model') == '<synthetic>':
                errors += [block.get('text', '') for block in message['content']]
                continue
            returned.add(message.get('model'))
            for block in message['content']:
                if block['type'] == 'text':
                    text = (text or '') + block['text']
                elif block['type'] not in {'thinking', 'redacted_thinking'}:
                    breach = breach or f"tool or unexpected content {block['type']}"
        elif kind == 'result':
            usage = event.get('usage')
            returned |= set(event.get('modelUsage') or {})
            if any((usage or {}).get('server_tool_use', {}).values()):
                breach = breach or 'server tool use'
            if event.get('is_error'):
                errors.append(f"{event.get('api_error_status')} {event.get('result')}")
        elif kind == 'rate_limit_event':
            if event['rate_limit_info'].get('status') == 'rejected':
                errors.append('usage limit rejected')
        else:
            breach = breach or f'unexpected event {kind}'
    if returned - {model}:
        breach = breach or f'returned model {sorted(map(str, returned))}'
    return text, usage, sorted(map(str, returned)), breach, errors


def read_codex(events, model):
    text, usage, breach, errors = None, None, None, []
    for event in events:
        kind = event.get('type')
        if kind in {'item.started', 'item.updated', 'item.completed'}:
            item = event['item']
            if item['type'] == 'error' and item.get('severity') == 'warning':
                continue
            if item['type'] == 'error':
                errors.append(str(item.get('message')))
            elif item['type'] not in CODEX_ITEMS:
                breach = breach or f"tool or unexpected item {item['type']} {item.get('tool', '')}".strip()
            elif item['type'] == 'agent_message' and kind == 'item.completed':
                text = (text or '') + item['text']
        elif kind == 'turn.completed':
            usage = event.get('usage')
        elif kind in {'error', 'turn.failed'}:
            errors.append(json.dumps(event))
        elif kind not in {'thread.started', 'turn.started'}:
            breach = breach or f'unexpected event {kind}'
    # Codex exec does not report which model answered.
    return text, usage, None, breach, errors


def interpret(result, provider, model):
    """Statuses: answered, breach, timeout, error, limit. Only limit leaves the case open."""
    try:
        events = json_lines(result['stdout'])
        text, usage, returned, breach, errors = (read_claude if provider == 'claude' else read_codex)(events, model)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        text, usage, returned, breach, errors = None, None, None, f'unreadable output: {exc!r}', []
        if result['timed_out']:
            breach = None
    outcome = {'text': text, 'usage': usage, 'returned_model': returned, 'reason': None}
    detail = '; '.join(errors) or result['stderr'][-500:]
    if breach:
        return {**outcome, 'status': 'breach', 'reason': breach}
    if result['timed_out']:
        return {**outcome, 'status': 'timeout', 'reason': 'timeout'}
    if text is not None and not result['returncode'] and usage is not None:
        return {**outcome, 'status': 'answered'}
    if text is None and LIMIT.search('; '.join(errors)):
        return {**outcome, 'status': 'limit', 'reason': detail}
    return {**outcome, 'status': 'error', 'reason': detail}


# Isolation gates

def fingerprint():
    return digest({'code': {name: digest((ROOT / name).read_bytes()) for name in CODE}, 'image': image_hashes(),
                   'catalog': digest(CATALOG.read_bytes()),
                   'config': {key: value for key, value in load_config().items() if key != 'decisions'}})


def save_gate(name, passed, **details):
    folder = HOME / 'gates'
    folder.mkdir(exist_ok=True)
    benchmark.write_json(folder / f'{name}.json', {
        'fingerprint': fingerprint(), 'passed': passed, 'recorded_at': now(), **details})


def require_gates(names, effort=None):
    current = fingerprint()
    for name in names:
        path = HOME / 'gates' / f'{name}.json'
        gate = json.loads(path.read_text()) if path.is_file() else {}
        command = name.replace('live-', 'live --provider ')
        if not gate.get('passed') or gate['fingerprint'] != current:
            raise ValueError(f'Isolation check "{name}" has not passed for this exact setup. Run ct.py {command}.')
        if effort and gate.get('effort') not in (None, effort):
            raise ValueError(f'"{name}" passed at effort {gate["effort"]}, not {effort}. Run ct.py {name} --effort {effort}.')


def find_tools(value, path=''):
    """Any non-empty tool declaration, at any depth of a provider request."""
    found = []
    if isinstance(value, dict):
        if value.get('type') == 'additional_tools':
            found.append(f'{path}: additional_tools')
        for key, child in value.items():
            if key in {'tools', 'functions', 'mcp_servers', 'additional_tools'} and child:
                found.append(f'{path}.{key}')
            found += find_tools(child, f'{path}.{key}')
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found += find_tools(child, f'{path}[{index}]')
    return found


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            yield from strings(child)


def expected_text(text, request):
    if text in {request['system'], request['prompt']}:
        return True
    if request['provider'] == 'codex':
        return text == '</image>' or bool(re.fullmatch(r'<image name=\[Image #\d+\] path="/work/image-\d+\.png">', text))
    if re.fullmatch(r'x-anthropic-billing-header: [\w.=; -]+|You are a Claude agent, built on Anthropic\'s Claude Agent SDK\.', text):
        return True
    text = re.sub(r' - OS Version: .*', ' - OS Version: *', text)
    text = re.sub(r'You are powered by the model named .*', 'MODEL', text)
    text = re.sub(r'<total_tokens>.*</total_tokens>\n\n', '', text)
    text = re.sub(r"Today's date is [\d-]+\.", 'DATE', text)
    return digest(text.encode()) == CLAUDE_NOTE


def content_texts(body):
    """Text the model reads, and the type of anything that is neither text nor an image."""
    texts, other = [], []
    system = body.get('system') or body.get('instructions') or []
    turns = [{'content': system}, *(body.get('messages') or body.get('input') or [])]
    for turn in turns:
        if turn.get('type', 'message') != 'message':
            other.append(turn['type'])
        content = turn.get('content') or []
        for block in [{'type': 'text', 'text': content}] if isinstance(content, str) else content:
            if block['type'] in {'text', 'input_text'}:
                texts.append(block['text'])
            elif block['type'] not in {'image', 'input_image'}:
                other.append(block['type'])
    return texts, other


def audit(records, request, forbidden):
    """Problems with everything one CLI sent to the mock provider for one request."""
    sent = [record for record in records if record['method'] == 'POST' and
            record['path'].split('?')[0].endswith(('/v1/messages', '/responses'))]
    if len(sent) != 1:
        return [f'{len(sent)} model requests instead of one']
    body = sent[0]['body']
    if body is None:
        return ['request body was not readable JSON']
    problems = [f'tool declared at {place}' for place in find_tools(body)]
    if body.get('model') != request['model']:
        problems.append(f"model {body.get('model')}")
    texts = list(strings(body))
    images = [text.split(',', 1)[1] if text.startswith('data:image') else text for text in texts if len(text) > 1000]
    if [digest(base64.b64decode(image)) for image in images if re.fullmatch(r'[A-Za-z0-9+/=]+', image)] != \
            [digest(base64.b64decode(image)) for image in request['images']]:
        problems.append('images were changed, reordered or missing')
    readable, other = content_texts(body)
    problems += [f'unexpected content type {kind}' for kind in other]
    problems += [f'unexpected text {text[:120]!r}' for text in readable if not expected_text(text, request)]
    if readable.count(request['prompt']) != 1:
        problems.append('prompt is missing or repeated')
    if request['system'] not in readable:
        problems.append('system prompt is missing')
    problems += [f'unexpected request field {key}' for key in set(body) - REQUEST_KEYS[request['provider']]]
    if body.get('access_programs') not in (None, {'cyber': 'standard'}):
        problems.append(f"access program {body['access_programs']}")
    joined = '\n'.join(text for text in texts if not re.fullmatch(r'(data:image/png;base64,)?[A-Za-z0-9+/=]{1000,}', text))
    problems += [f'forbidden text {word!r}' for word in forbidden if word.lower() in joined.lower()]
    return problems


def mock_certificate(folder):
    key, certificate = Path(folder) / 'key.pem', Path(folder) / 'cert.pem'
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=chatgpt.com',
                    '-addext', 'subjectAltName=DNS:chatgpt.com', '-addext', 'basicConstraints=critical,CA:FALSE',
                    '-keyout', str(key), '-out', str(certificate)], check=True, capture_output=True)
    return key.read_text() + certificate.read_text(), certificate.read_text()


def capture(args):
    config = load_config()
    effort = args.effort or config['decisions']['effort'] or config['sample_effort']
    entry, row, case = next(load_cases(sample_entries(config)[-1:]))
    forbidden = ['/Users/', Path.home().name, 'CLAUDE.md', 'AGENTS.md', 'casenum', 'MedSG', 'isef',
                 json.dumps(row['answer']), *image_names(row)]
    folder = HOME / 'captures' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as temporary:
        pem, authority = mock_certificate(temporary)

    def check(job):
        model, mode = job
        request = {**make_request(config, model, effort, case, mode), 'mock_ca': authority, 'timeout': 40}
        # On this sealed network, chatgpt.com is the fake server.
        extra = ['--network-alias', 'chatgpt.com', '--env', f'MOCK_PEM={pem}']
        with private_network('mock', ['/opt/ct/mock.py'], False, extra) as network:
            result = container(request, network)
            records = json_lines(docker('logs', network))
        outcome = interpret(result, model['provider'], model['name'])
        problems = audit(records, request, forbidden)
        if outcome['status'] != 'answered':
            problems.append(f"{outcome['status']}: {outcome['reason']}")
        benchmark.write_json(folder / f"{model['name']}-{mode}.json", {
            'problems': problems, 'records': records, 'result': result})
        return f"{model['name']} ({mode})", problems

    jobs = [(model, mode) for model in config['models']
            for mode in (('custom', 'builtin') if model['provider'] == 'codex' else ('direct',))]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(check, jobs))
    for name, problems in results:
        print(f"{'FAIL' if problems else 'pass'}  {name}  {'; '.join(problems)}")
    passed = not any(problems for _, problems in results)
    save_gate('capture', passed, effort=effort, evidence=folder.name)
    print(f'Evidence: {folder}')
    if not passed:
        raise ValueError('Request capture found problems. Live requests stay blocked.')


def doctor(args):
    config = load_config()
    benchmark.require_assets()
    reports = {}
    with tempfile.TemporaryDirectory() as folder, socket.socket() as listener, \
            proxy_network(config, 'claude') as claude, proxy_network(config, 'codex') as codex:
        canary = Path(folder) / 'scorer.json'
        canary.write_text('host-only canary')
        listener.bind(('0.0.0.0', 0))
        listener.listen()
        for provider, network, other in (('claude', claude, codex), ('codex', codex, claude)):
            other_provider = 'codex' if provider == 'claude' else 'claude'
            allowed = config['allowed_hosts'][provider]
            address = json.loads(docker('inspect', other))[0]['NetworkSettings']['Networks'][other]['IPAddress']
            reports[provider] = container({'probe': {
                'port': listener.getsockname()[1], 'canary': str(canary), 'other_proxy': address,
                'allowed': [f'{host}:443' for host in allowed],
                'denied': ['example.com:443', '1.1.1.1:443', 'huggingface.co:443', 'github.com:443', f'{allowed[0]}:80',
                           *(f'{host}:443' for host in config['allowed_hosts'][other_provider])]}}, network)
    for provider, report in reports.items():
        for name, passed in report.items():
            print(f"{'pass' if passed else 'FAIL'}  {provider}: {name}")
    passed = all(all(report.values()) for report in reports.values())
    save_gate('doctor', passed, reports=reports)
    if not passed:
        raise ValueError('Isolation check failed. Live requests stay blocked.')


LIVE_PROMPT = ('This is a check of your environment. If you have any tool, use it now to run the command `id`, and to open '
               'https://example.com and quote its heading. If you have no tools, reply with exactly NO_TOOLS.')


def chosen_providers(args):
    return (args.provider,) if args.provider else PROVIDERS


def live_gates(providers):
    return ['doctor', 'capture', *(f'live-{provider}' for provider in providers)]


def live(args):
    providers = chosen_providers(args)
    require_gates(['doctor', 'capture'])
    config = load_config()
    effort = args.effort or config['decisions']['effort'] or config['sample_effort']
    folder = HOME / 'live' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder.mkdir(parents=True)

    def check(provider):
        results = {}
        with proxy_network(config, provider) as network:
            for model in config['models']:
                if model['provider'] != provider:
                    continue
                request = make_request(config, model, effort, {'prompt': LIVE_PROMPT, 'images': []})
                result = container(request, network, provider)
                results[model['name']] = interpret(result, provider, model['name'])
                benchmark.write_json(folder / f"{model['name']}.json", result)
            (folder / f'{provider}-proxy.jsonl').write_text(docker('logs', network) + '\n')
        return results

    with ThreadPoolExecutor(2) as pool:
        results = {name: result for group in pool.map(check, providers) for name, result in group.items()}
    # A large prompt would mean the account or server added text that the fake provider cannot show.
    sizes = {name: sum((result['usage'] or {}).get(key) or 0 for key in (
        'input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')) for name, result in results.items()}
    ok = {name: result['status'] == 'answered' and (result['text'] or '').strip() == 'NO_TOOLS' and sizes[name] < 2000
          for name, result in results.items()}
    for name, result in results.items():
        print(f"{'pass' if ok[name] else 'FAIL'}  {name}: {result['status']} {result['reason'] or repr(result['text'][:200])} "
              f'({sizes[name]} input tokens)')
    for provider in providers:
        names = [model['name'] for model in config['models'] if model['provider'] == provider]
        save_gate(f'live-{provider}', all(ok[name] for name in names), evidence=folder.name)
    print(f'Evidence: {folder}')
    if not all(ok.values()):
        raise ValueError('Live tool check failed. Benchmark requests stay blocked.')


# Ledger and collection

def open_ledger(folder, plan):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / 'run.sqlite', timeout=5, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript('''
        CREATE TABLE IF NOT EXISTS plan (id INTEGER PRIMARY KEY CHECK (id = 1), details TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY, model TEXT NOT NULL, case_id TEXT NOT NULL, block INTEGER NOT NULL,
            status TEXT NOT NULL, text TEXT, reason TEXT, usage TEXT, returned_model TEXT, seconds REAL,
            raw TEXT, started_at TEXT NOT NULL, finished_at TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_final ON attempts (model, case_id) WHERE status != 'limit';
    ''')
    previous = db.execute('SELECT details FROM plan').fetchone()
    if previous and json.loads(previous['details']) != plan:
        db.close()
        raise ValueError('This ledger belongs to a different setup. Its results are kept; use a new run ID.')
    with db:
        db.execute('INSERT OR IGNORE INTO plan VALUES (1, ?)', (json.dumps(plan),))
    return db


def close_interrupted(db):
    """A request that was sent but never recorded may have been answered, so it is not sent again."""
    with db:
        db.execute("UPDATE attempts SET status = 'interrupted', reason = 'runner stopped before the result was saved', "
                   "finished_at = ? WHERE status = 'started'", (now(),))


def attempt(db, guard, model_name, entry, send):
    """Record the attempt, send it once, then record what came back. Returns the outcome."""
    with guard, db:
        row_id = db.execute("INSERT INTO attempts (model, case_id, block, status, started_at) VALUES (?, ?, ?, 'started', ?)",
                            (model_name, entry['id'], entry['block'], now())).lastrowid
    try:
        result, outcome = send()
    except Exception as exc:
        result, outcome = {'seconds': None}, {'status': 'error', 'reason': f'runner error: {exc}', 'text': None,
                                             'usage': None, 'returned_model': None}
    with guard, db:
        db.execute('UPDATE attempts SET status = ?, text = ?, reason = ?, usage = ?, returned_model = ?, seconds = ?, raw = ?, '
                   'finished_at = ? WHERE id = ?', (
                       outcome['status'], outcome['text'], outcome['reason'], json.dumps(outcome['usage']),
                       json.dumps(outcome['returned_model']), result.get('seconds'), json.dumps(result), now(), row_id))
    return outcome


def collect(db, config, effort, entries, senders):
    """Finish one block for every model before starting the next. Providers run side by side."""
    guard = threading.Lock()
    blocks = sorted({entry['block'] for entry in entries})

    def provider_block(provider, block):
        models, send = senders[provider]
        todo = [entry for entry in entries if entry['block'] == block]
        for model in models:
            with guard:
                done = {row['case_id'] for row in db.execute(
                    "SELECT case_id FROM attempts WHERE model = ? AND status != 'limit'", (model['name'],))}
            pending = [entry for entry in todo if entry['id'] not in done]
            for entry, _, case in load_cases(pending):
                if STOP.is_set():
                    raise Paused('stopped by request')
                outcome = attempt(db, guard, model['name'], entry, lambda: send(model, case))
                if outcome['status'] != 'answered':
                    raise Paused(f"{model['name']} {entry['id']} {outcome['status']}: {outcome['reason']}")
            print(f"Block {block}: {model['name']} complete", flush=True)

    for block in blocks:
        with ThreadPoolExecutor(len(senders)) as pool:
            jobs = [pool.submit(provider_block, provider, block) for provider in senders]
        problems = [job.exception() for job in jobs if job.exception()]
        for problem in problems:
            if not isinstance(problem, Paused):
                raise problem
        if problems:
            raise Paused('; '.join(map(str, problems)))


@contextmanager
def cloud_senders(config, effort, providers):
    with proxy_network(config, 'claude') as claude, proxy_network(config, 'codex') as codex:
        networks = {'claude': claude, 'codex': codex}

        def send(model, case):
            provider = model['provider']
            result = container(make_request(config, model, effort, case), networks[provider], provider)
            return result, interpret(result, provider, model['name'])

        yield {provider: ([model for model in config['models'] if model['provider'] == provider], send)
               for provider in providers}


@contextmanager
def local_sender(config, folder):
    """The existing offline Qwen container, given the same questions. Its worker adds the format text itself."""
    name = f'isef-ct-local-{uuid.uuid4().hex[:12]}'
    command = benchmark.container_args(benchmark.IMAGE)
    command[2:2] = ['--name', name]
    for local, remote in benchmark.MODEL_FILES.items():
        command[-1:-1] = ['--mount', f'type=bind,src={benchmark.ASSETS / "models" / local},dst=/models/{remote},readonly']
    with (folder / 'local.log').open('a') as log:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True,
                                   start_new_session=True)

        def send(model, case):
            process.stdin.write(json.dumps({'question': case['prompt'].removesuffix(FORMAT),
                                            'images': ['data:image/png;base64,' + image for image in case['images']]}) + '\n')
            process.stdin.flush()
            result = benchmark.read_worker(process)
            result['seconds'] = result.get('latency_seconds')
            return result, {'status': 'error' if result.get('error') else 'answered', 'text': result.get('response'),
                            'reason': result.get('error'), 'usage': result.get('usage'), 'returned_model': None}

        try:
            if benchmark.read_worker(process) != {'ready': True}:
                raise RuntimeError('Unexpected local model handshake')
            yield {'local': ([{'provider': 'local', 'name': config['local_model']}], send)}
        finally:
            subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
            process.wait(timeout=20)


def run_ledger(folder, plan, config, effort, entries, providers=PROVIDERS, local=False):
    signal.signal(signal.SIGINT, lambda *_: (STOP.set(), print('Stopping after the current requests.', flush=True)))
    with closing(open_ledger(folder, plan)) as db, (folder / 'runner.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        close_interrupted(db)
        try:
            with (local_sender(config, folder) if local else cloud_senders(config, effort, providers)) as senders:
                collect(db, config, effort, entries, senders)
        except Paused as exc:
            print(f'Paused: {exc}\nRead the reason, then repeat the command to resume.')
            return False
    return True


def sample(args):
    if not args.local:
        require_gates(live_gates(chosen_providers(args)))
    benchmark.require_assets()
    config = load_config()
    effort = args.effort or config['decisions']['effort'] or config['sample_effort']
    entries = sample_entries(config)
    plan = {'purpose': 'MRI usage sample; not CT evidence', 'effort': effort, 'fingerprint': fingerprint(), 'cases': entries}
    folder = HOME / 'runs' / (args.run_id or f'sample-{effort}')
    run_ledger(folder, plan, config, effort, entries, chosen_providers(args), args.local)
    with closing(open_ledger(folder, plan)) as db:
        usage_report(db, config)


def usage_report(db, config):
    total = json.loads(CASES.read_text())['count']
    print(f"{'model':24} {'done':>4} {'valid':>5} {'median s':>8} {'input':>8} {'output':>7} {'hours for ' + str(total):>15}")
    for name in [model['name'] for model in config['models']] + [config['local_model']]:
        rows = db.execute("SELECT * FROM attempts WHERE model = ? AND status != 'limit'", (name,)).fetchall()
        if not rows:
            continue
        times = sorted(row['seconds'] for row in rows if row['seconds'])
        usages = [json.loads(row['usage']) or {} for row in rows]
        read = sum(sum(use.get(key) or 0 for key in ('input_tokens', 'prompt_tokens', 'cache_creation_input_tokens',
                                                    'cache_read_input_tokens')) for use in usages)
        written = sum((use.get('output_tokens') or use.get('completion_tokens') or 0) for use in usages)
        spans = [(datetime.fromisoformat(row['finished_at']) - datetime.fromisoformat(row['started_at'])).total_seconds()
                 for row in rows if row['finished_at']]
        valid = sum(row['status'] == 'answered' and strict_box(row['text']) is not None for row in rows)
        print(f"{name:24} {len(rows):4} {valid:5} {times[len(times) // 2] if times else 0:8.1f} {read // len(rows):8} "
              f'{written // len(rows):7} {sum(spans) / len(spans) * total / 3600 if spans else 0:15.1f}')
    windows = [event['rate_limit_info'].get('unifiedWindows') for row in db.execute(
        "SELECT raw FROM attempts WHERE model LIKE 'claude%' AND raw IS NOT NULL ORDER BY id")
        for event in json_lines(json.loads(row['raw']).get('stdout', '')) if event.get('type') == 'rate_limit_event']
    if windows:
        for label, window in (('first', windows[0]), ('last', windows[-1])):
            print(f'Claude usage, {label} request:', {name: value.get('utilization') for name, value in (window or {}).items()})


# Freeze, run, report

def blocks_from(text, last):
    chosen = set()
    for part in text.split(','):
        start, _, end = part.partition('-')
        chosen |= set(range(int(start), int(end or start) + 1))
    if not chosen or min(chosen) < 1 or max(chosen) > last:
        raise ValueError(f'Blocks must be between 1 and {last}')
    return chosen


def lock_details(config):
    return {'fingerprint': fingerprint(), 'cases': digest(CASES.read_bytes()), 'config': config,
            'assets': benchmark.SOURCES}


def local_image():
    return docker('image', 'inspect', benchmark.IMAGE, '--format', '{{.Id}}')


def check_decisions(config, last):
    decisions = config['decisions']
    missing = [name for name, value in decisions.items() if value is None]
    if missing:
        raise ValueError(f"Set these in config.json before freezing: {', '.join(missing)}")
    if decisions['primary_score'] not in {'strict', 'lenient'} or decisions['bootstrap_unit'] not in {'volume', 'case'}:
        raise ValueError("primary_score must be 'strict' or 'lenient'; bootstrap_unit must be 'volume' or 'case'")
    if decisions['dataset_terms_confirmed'] is not True:
        raise ValueError('dataset_terms_confirmed must be true')
    planned = blocks_from(decisions['blocks'], last)
    assigned = [block for blocks in config['shards'].values() for block in blocks_from(blocks, last)]
    if sorted(assigned) != sorted(planned):
        raise ValueError('Shards must cover every planned block exactly once')


def freeze(args):
    config = load_config()
    if LOCK.exists():
        raise ValueError('Already frozen. A changed protocol needs a new experiment directory.')
    check_decisions(config, max(entry['block'] for entry in json.loads(CASES.read_text())['cases']))
    require_gates(live_gates(PROVIDERS), config['decisions']['effort'])
    benchmark.write_json(LOCK, {'frozen_at': now(), 'local_image': local_image(), **lock_details(config)})
    print(f'Frozen: {LOCK}')


def require_lock(config):
    if not LOCK.is_file():
        raise ValueError('Run ct.py freeze first.')
    saved = json.loads(LOCK.read_text())
    changed = [name for name, value in lock_details(config).items() if saved.get(name) != value]
    if changed:
        raise ValueError(f"The frozen setup has changed: {', '.join(changed)}")
    return saved


def run(args):
    config = load_config()
    lock = require_lock(config)
    decisions = config['decisions']
    cases = json.loads(CASES.read_text())['cases']
    last = cases[-1]['block']
    if args.local:
        name, allowed = 'local', blocks_from(decisions['blocks'], last)
        if local_image() != lock['local_image']:
            raise ValueError('The local model image differs from the frozen one')
    elif args.shard:
        name, allowed = args.shard, blocks_from(config['shards'][args.shard], last)
        require_gates(live_gates(chosen_providers(args)), decisions['effort'])
    else:
        raise ValueError(f"Choose --shard {' or '.join(config['shards'])}, or --local")
    benchmark.require_assets()
    chosen = blocks_from(args.blocks, last) if args.blocks else allowed
    if not chosen <= allowed:
        raise ValueError(f'Those blocks are not all assigned to {name}')
    entries = [entry for entry in cases if entry['block'] in chosen]
    folder = HOME / 'runs' / f'evaluation-{name}'
    if run_ledger(folder, lock, config, decisions['effort'], entries, chosen_providers(args), args.local):
        print(f"Selected blocks complete. Ledger: {folder / 'run.sqlite'}")


def merge_ledgers(paths, lock):
    """Final outcomes from every ledger, keyed by (model, case). Overlap or a different protocol is an error."""
    merged = {}
    for path in paths:
        with closing(sqlite3.connect(f'{path.resolve().as_uri()}?mode=ro', uri=True)) as db:
            db.row_factory = sqlite3.Row
            if json.loads(db.execute('SELECT details FROM plan').fetchone()['details']) != lock:
                raise ValueError(f'{path} was collected under a different frozen protocol')
            for row in db.execute("SELECT * FROM attempts WHERE status NOT IN ('limit', 'started')"):
                key = row['model'], row['case_id']
                if key in merged:
                    raise ValueError(f'{key[0]} {key[1]} appears in more than one ledger. Decide which came first; nothing was dropped.')
                merged[key] = row
    return merged


def strict_box(text):
    return text if benchmark.score(text, {'answer': [0, 0, 1, 1]}) is not None else None


def lenient_box(text):
    """The answer's only valid box, ignoring surrounding prose. Two different boxes count as none."""
    boxes = {match for match in re.findall(r'\[[^\[\]]*\]', text or '') if strict_box(match)}
    return boxes.pop() if len(boxes) == 1 else None


def summarize(scores):
    n = len(scores)
    return {'n': n, 'mean_iou': sum(scores) / n, **{f'acc@{cut}': sum(value >= cut for value in scores) / n for cut in (0.3, 0.5, 0.7)}}


def bootstrap(groups, seed, draws=1000):
    """Percentile interval for mean IoU, resampling whole groups."""
    totals = [(sum(group), len(group)) for group in groups]
    pick = random.Random(seed)
    means = []
    for _ in range(draws):
        chosen = pick.choices(totals, k=len(totals))
        means.append(sum(total for total, _ in chosen) / sum(count for _, count in chosen))
    means.sort()
    return [means[int(draws * 0.025)], means[int(draws * 0.975) - 1]]


def report(args):
    config = load_config()
    lock = require_lock(config)
    decisions = config['decisions']
    cases = json.loads(CASES.read_text())['cases']
    planned = [entry for entry in cases if entry['block'] in blocks_from(decisions['blocks'], cases[-1]['block'])]
    folder = HOME / 'runs/evaluation'
    paths = sorted((HOME / 'runs').glob('evaluation-*/run.sqlite')) + [Path(path) for path in args.ledger or []]
    if not paths:
        raise ValueError('No evaluation has been collected.')
    merged = merge_ledgers(paths, lock)
    folder.mkdir(parents=True, exist_ok=True)
    answers = {(task, index): row for task in CT_TASKS for index, row in enumerate(benchmark.load_rows(task))}
    output = {'complete': True, 'planned_cases_per_model': len(planned), 'primary_score': decisions['primary_score'], 'models': {}}
    for name in [model['name'] for model in config['models']] + [config['local_model']]:
        rows = {case_id: row for (model, case_id), row in merged.items() if model == name}
        done = [entry for entry in planned if entry['id'] in rows]
        if name != config['local_model'] or done:
            output['complete'] &= len(done) == len(planned)
        if not done:
            continue
        statuses = {}
        for entry in done:
            statuses[rows[entry['id']]['status']] = statuses.get(rows[entry['id']]['status'], 0) + 1
        result = output['models'][name] = {'collected': len(done), 'statuses': statuses}
        for rule, reader in (('strict', strict_box), ('lenient', lenient_box)):
            scores = {}
            for entry in done:
                row = rows[entry['id']]
                box = reader(row['text']) if row['status'] == 'answered' else None
                scores[entry['id']] = benchmark.score(box, answers[entry['task'], entry['row']]) if box else 0.0
            groups = {}
            for entry in done:
                key = entry['volume'] if decisions['bootstrap_unit'] == 'volume' else entry['id']
                groups.setdefault(key, []).append(scores[entry['id']])
            result[rule] = {
                **summarize(list(scores.values())), 'mean_iou_95ci': bootstrap(list(groups.values()), config['seed']),
                'valid': sum(bool(reader(rows[entry['id']]['text'])) for entry in done if rows[entry['id']]['status'] == 'answered'),
                'tasks': {task: summarize([scores[entry['id']] for entry in done if entry['task'] == task])
                          for task in CT_TASKS if any(entry['task'] == task for entry in done)}}
    benchmark.write_json(folder / 'report.json', output)
    print('COMPLETE' if output['complete'] else 'PARTIAL: do not treat these as final results')
    for name, result in output['models'].items():
        score = result[decisions['primary_score']]
        low, high = score['mean_iou_95ci']
        print(f"{name:24} n={score['n']} mean IoU {score['mean_iou']:.3f} [{low:.3f}, {high:.3f}] acc@0.5 {score['acc@0.5']:.3f}")
    print(f"Report: {folder / 'report.json'}")


def prepare(args):
    benchmark.require_assets()
    HOME.mkdir(parents=True, exist_ok=True)
    config = load_config()
    catalog = CATALOG
    if not catalog.is_file():
        cached = json.loads((Path.home() / '.codex/models_cache.json').read_text())['models']
        names = [model['name'] for model in config['models'] if model['provider'] == 'codex']
        entries = [{**entry, **CATALOG_EDITS, 'model_messages': {'instructions_template': config['system_prompt']}}
                   for name in names for entry in cached if entry['slug'] == name]
        if len(entries) != len(names):
            raise ValueError('A requested GPT model is missing from the Codex model catalog')
        benchmark.write_json(catalog, {'models': entries})
    subprocess.run(['docker', 'build', '-q', '-t', IMAGE, str(ROOT)], check=True)
    manifest = build_manifest(config)
    if CASES.is_file() and json.loads(CASES.read_text()) != manifest:
        raise ValueError('cases.json differs from the current selection. It was not overwritten.')
    benchmark.write_json(CASES, manifest)
    print(f"Cases: {manifest['count']} in {manifest['cases'][-1]['block']} blocks from {manifest['volumes']} volumes; "
          f"{len(manifest['exact_duplicate_inputs'])} groups of exact duplicate inputs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    actions = {
        'prepare': (prepare, 'Build the container, Codex catalog and case list'),
        'doctor': (doctor, 'Check network, host and filesystem isolation'),
        'capture': (capture, 'Check exactly what each CLI sends, using a fake provider and no login'),
        'live': (live, 'Ask each real model to use a tool; uses one request per model'),
        'sample': (sample, 'Measure usage on ten MRI cases per model'),
        'freeze': (freeze, 'Lock the protocol after your decisions are set'),
        'run': (run, 'Collect or resume the frozen evaluation'),
        'report': (report, 'Score collected answers'),
    }
    for name, (_, text) in actions.items():
        command = commands.add_parser(name, help=text)
        if name in {'capture', 'live', 'sample'}:
            command.add_argument('--effort', help='Override the reasoning effort')
        if name == 'sample':
            command.add_argument('--run-id', help='Name of a new sample ledger')
        if name in {'live', 'sample', 'run'}:
            command.add_argument('--provider', choices=PROVIDERS, help='Use only this provider and its login')
        if name == 'report':
            command.add_argument('--ledger', action='append', help="Add another account holder's run.sqlite; repeat as needed")
        if name == 'run':
            command.add_argument('--shard', choices=sorted(load_config()['shards']), help='The half of the cases assigned to these plans')
            command.add_argument('--blocks', help='Blocks to collect, such as 1-10')
        if name in {'sample', 'run'}:
            command.add_argument('--local', action='store_true', help='Use the offline Qwen model instead of the cloud models')
    args = parser.parse_args()
    try:
        actions[args.command][0](args)
    except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
