"""Container side: run one CLI request from stdin and print the raw result as one JSON line."""
import base64
import errno
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time

WORK = Path('/work')
CLAUDE_TOKEN = Path('/run/ct/claude_token')
CODEX_AUTH = Path('/run/ct/codex/auth.json')
DISABLED_FEATURES = [
    'apps', 'browser_use', 'browser_use_external', 'code_mode_host', 'computer_use', 'current_time_reminder',
    'deferred_executor', 'goals', 'hooks', 'host_skills_read', 'image_generation', 'in_app_browser', 'memories',
    'multi_agent_v2', 'plugins', 'remote_plugin', 'request_permissions_tool', 'shell_snapshot',
    'shell_tool', 'sleep_tool', 'statsig_gates', 'token_budget', 'tool_suggest', 'unified_exec', 'view_image',
    'workspace_dependencies',
]


def codex_config(request):
    mock = request.get('mock')
    lines = [
        f'model = {json.dumps(request["model"])}',
        f'model_reasoning_effort = {json.dumps(request["effort"])}',
        'model_catalog_json = "/work/codex/catalog.json"',
        'cli_auth_credentials_store = "file"',
        'web_search = "disabled"',
        'approval_policy = "never"',
        'sandbox_mode = "read-only"',
        'project_doc_max_bytes = 0',
        'check_for_update_on_startup = false',
        'include_permissions_instructions = false',
        'include_apps_instructions = false',
        'include_collaboration_mode_instructions = false',
        'include_environment_context = false',
    ]
    if mock == 'custom':
        lines.append('model_provider = "mock"')
    lines += ['[tools.update_plan]', 'enabled = false', '[tools.experimental_request_user_input]', 'enabled = false',
              '[agents]', 'enabled = false', '[skills.bundled]', 'enabled = false',
              '[analytics]', 'enabled = false', '[features]']
    lines += [f'{name} = false' for name in DISABLED_FEATURES]
    if mock:
        lines.append('enable_request_compression = false')
    if mock == 'custom':
        lines += ['[model_providers.mock]', 'name = "Mock"', 'base_url = "http://mock:8080/v1"', 'env_key = "MOCK_KEY"',
                  'wire_api = "responses"', 'requires_openai_auth = false', 'supports_websockets = false',
                  'request_max_retries = 0', 'stream_max_retries = 0']
    return '\n'.join(lines) + '\n'


def fake_chatgpt_auth():
    def part(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip('=')
    claims = {'exp': 4102444800, 'email': 'mock@example.invalid', 'https://api.openai.com/auth': {
        'chatgpt_account_id': 'mock', 'chatgpt_user_id': 'mock', 'chatgpt_plan_type': 'plus'}}
    token = f"{part({'alg': 'none', 'typ': 'JWT'})}.{part(claims)}.c2ln"
    now = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    return {'auth_mode': 'chatgpt', 'OPENAI_API_KEY': None, 'last_refresh': now,
            'tokens': {'id_token': token, 'access_token': token, 'refresh_token': 'mock', 'account_id': 'mock'}}


def codex_command(request, env):
    home = WORK / 'codex'
    home.mkdir(mode=0o700)
    env['CODEX_HOME'] = str(home)
    (home / 'config.toml').write_text(codex_config(request))
    (home / 'catalog.json').write_text(json.dumps(request['catalog']))
    if request.get('mock') == 'custom':
        env['MOCK_KEY'] = 'dummy'
    elif request.get('mock') == 'builtin':
        (home / 'auth.json').write_text(json.dumps(fake_chatgpt_auth()))
        (WORK / 'mock-ca.pem').write_text(request['mock_ca'])
        env['CODEX_CA_CERTIFICATE'] = env['SSL_CERT_FILE'] = str(WORK / 'mock-ca.pem')
    else:
        shutil.copyfile(CODEX_AUTH, home / 'auth.json')
        (home / 'auth.json').chmod(0o600)
    # --image takes every value up to the next option, so it must not come last.
    images = []
    for index, data in enumerate(request['images']):
        path = WORK / f'image-{index}.png'
        path.write_bytes(base64.b64decode(data))
        images += ['--image', str(path)]
    return (['codex', 'exec', *images, '--strict-config', '--ignore-rules', '--ephemeral',
             '--skip-git-repo-check', '--color', 'never', '--json', '-'], request['prompt'])


def claude_command(request, env):
    env.update(CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1', CLAUDE_CODE_DISABLE_AUTO_MEMORY='1',
               CLAUDE_CODE_DISABLE_ARTIFACT='1', ENABLE_CLAUDEAI_MCP_SERVERS='false', DISABLE_AUTOUPDATER='1',
               DISABLE_TELEMETRY='1', DISABLE_ERROR_REPORTING='1')
    if request.get('mock'):
        env.update(ANTHROPIC_BASE_URL='http://mock:8080', CLAUDE_CODE_OAUTH_TOKEN='sk-ant-oat01-mock')
    else:
        env['CLAUDE_CODE_OAUTH_TOKEN'] = CLAUDE_TOKEN.read_text().strip()
    content = [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': data}}
               for data in request['images']]
    content.append({'type': 'text', 'text': request['prompt']})
    command = ['claude', '-p', '--safe-mode', '--strict-mcp-config', '--disable-slash-commands', '--tools', '',
               '--no-session-persistence', '--no-chrome', '--setting-sources', '', '--system-prompt', request['system'],
               '--model', request['model'], '--effort', request['effort'],
               '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose']
    return command, json.dumps({'type': 'user', 'message': {'role': 'user', 'content': content}}) + '\n'


def save_codex_auth():
    # Codex may rotate its tokens. Losing the new ones would end the login.
    current = (WORK / 'codex/auth.json').read_bytes()
    if current != CODEX_AUTH.read_bytes():
        json.loads(current)
        partial = CODEX_AUTH.with_name('auth.json.new')
        partial.write_bytes(current)
        partial.chmod(0o600)
        partial.replace(CODEX_AUTH)


def execute(request):
    env = {key: os.environ[key] for key in ('PATH', 'HTTPS_PROXY', 'https_proxy') if key in os.environ}
    env.update(HOME=str(WORK), TMPDIR=str(WORK), LANG='C.UTF-8', NO_PROXY='mock,chatgpt.com' if request.get('mock') else '')
    is_codex = request['provider'] == 'codex'
    command, payload = (codex_command if is_codex else claude_command)(request, env)
    folder = WORK / 'empty'
    folder.mkdir()
    start = time.monotonic()
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, cwd=folder, env=env, start_new_session=True)
    timed_out = False
    try:
        stdout, stderr = process.communicate(payload, timeout=request['timeout'])
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
    seconds = round(time.monotonic() - start, 3)
    if is_codex and not request.get('mock'):
        save_codex_auth()
    return {'returncode': process.returncode, 'timed_out': timed_out, 'stdout': stdout, 'stderr': stderr, 'seconds': seconds}


def blocked(host, port):
    try:
        with socket.create_connection((host, port), timeout=3):
            return False
    except OSError:
        return True


def unresolved(host):
    try:
        socket.getaddrinfo(host, 443)
        return False
    except OSError:
        return True


def connect_status(target):
    with socket.create_connection(('proxy', 3128), timeout=10) as proxy:
        proxy.sendall(f'CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n'.encode())
        return int(proxy.recv(1024).split()[1])


def probe(details):
    try:
        Path('/write-probe').touch()
        readonly = False
    except OSError as exc:
        readonly = exc.errno == errno.EROFS
    report = {
        'direct_internet_blocked': blocked('1.1.1.1', 443),
        'external_dns_blocked': unresolved('example.com'),
        'host_blocked': all(blocked(host, details['port']) for host in ('192.168.65.1', '192.168.65.254', 'host.docker.internal')),
        'other_proxy_unreachable': blocked(details['other_proxy'], 3128),
        'host_file_hidden': not Path(details['canary']).exists(),
        'readonly_root': readonly,
        'unprivileged': os.getuid() == 65534 and 'CapEff:\t0000000000000000' in Path('/proc/self/status').read_text(),
        'no_code_mode_host': shutil.which('codex-code-mode-host') is None,
    }
    for target in details['allowed']:
        report[f'allowed {target}'] = connect_status(target) == 200
    for target in details['denied']:
        report[f'denied {target}'] = connect_status(target) == 403
    return report


def main():
    request = json.loads(sys.stdin.readline())
    print(json.dumps(probe(request['probe']) if 'probe' in request else execute(request)))


if __name__ == '__main__':
    main()
