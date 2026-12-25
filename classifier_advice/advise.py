"""Ask both classifiers for grid advice, with a spending cap and a record of every call."""
import base64
from contextlib import closing
import json
import math
import os
from pathlib import Path
import random
import sqlite3
import ssl
import struct
import sys
import time
import urllib.error
import urllib.request
import zlib

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'ct_benchmark'))
import ct  # noqa: E402
from ct import FORMAT, benchmark, digest, now  # noqa: E402

HOME = Path(os.environ.get('ISEF_ADVICE_HOME', Path.home() / 'Library/Application Support/ISEF/classifier_advice')).resolve()
KEYS = {'jev': ('TYPESAFE_API_KEY', Path.home() / '.config/isef-pilot/typesafe.env'),
        'openai': ('OPENAI_API_KEY', Path.home() / '.config/isef-ct/openai.env')}
URLS = {'jev': 'https://api.typesafe.ai/v1/systemone', 'openai': 'https://api.openai.com/v1/decisions'}
CLASSIFIERS = ('jev', 'openai')


class CallFailed(Exception):
    """The provider gave no answer. The case stays open."""


def load_config():
    return json.loads((ROOT / 'config.json').read_text())


# Images

def png_size(data):
    return struct.unpack('>II', data[16:24])


def png_pixels(data):
    """Rows of raw RGB bytes from an 8-bit, non-interlaced RGB PNG, the only kind in the benchmark."""
    width, height, depth, color, _, _, interlace = struct.unpack('>IIBBBBB', data[16:29])
    if (depth, color, interlace) != (8, 2, 0):
        raise ValueError('Only 8-bit, non-interlaced RGB PNG images are supported')
    packed, position = b'', 8
    while position < len(data):
        size, kind = struct.unpack_from('>I4s', data, position)
        if kind == b'IDAT':
            packed += data[position + 8:position + 8 + size]
        position += size + 12
    raw, stride = zlib.decompress(packed), width * 3
    previous, rows = bytearray(stride), []
    for index in range(height):
        start = index * (stride + 1)
        method, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            up = previous[i]
            corner = previous[i - 3] if i >= 3 else 0
            if method == 1:
                row[i] = (row[i] + left) & 255
            elif method == 2:
                row[i] = (row[i] + up) & 255
            elif method == 3:
                row[i] = (row[i] + (left + up) // 2) & 255
            elif method == 4:
                guess = left + up - corner
                a, b, c = abs(guess - left), abs(guess - up), abs(guess - corner)
                row[i] = (row[i] + (left if a <= b and a <= c else up if b <= c else corner)) & 255
            elif method:
                raise ValueError('Unknown PNG filter')
        rows.append(bytes(row))
        previous = row
    return rows


def make_png(rows):
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    header = struct.pack('>IIBBBBB', len(rows[0]) // 3, len(rows), 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
            + chunk(b'IDAT', zlib.compress(b''.join(b'\0' + row for row in rows))) + chunk(b'IEND', b''))


def pad(data, config):
    """Centre a small image on a plain canvas without changing its pixels. Larger images are returned unchanged."""
    width, height = png_size(data)
    if min(width, height) >= config['smallest_side']:
        return data
    side, border = max(config['canvas'], width, height), bytes(config['border_rgb'])
    left, top = (side - width) // 2, (side - height) // 2
    rows = [border * left + row + border * (side - width - left) for row in png_pixels(data)]
    return make_png([border * side] * top + rows + [border * side] * (side - height - top))


# Requests and answers

def cells(config):
    return {f'row {row}, column {column}': (row, column)
            for row in range(1, config['grid'] + 1) for column in range(1, config['grid'] + 1)}


def classifier_request(name, case, config):
    question = case['prompt'].removesuffix(FORMAT)
    images = [base64.b64encode(pad(base64.b64decode(image), config)).decode() for image in case['images']]
    options = {value: f'The centre of the target is in row {row} from the top and column {column} from the left.'
               for value, (row, column) in cells(config).items()}
    model, instructions = config['classifiers'][name]['model'], config['classifier_instructions']
    if name == 'jev':
        # References are matched as plain text, so they must not occur anywhere else in the request.
        names = [f'ref-{digest([index, image])[:24]}' for index, image in enumerate(images, 1)]
        return {'model': model,
                'state': {'question': question, **{f'image_{index}': ref for index, ref in enumerate(names, 1)}},
                'assets': {ref: {'type': 'image', 'format': 'png', 'data_base64': image} for ref, image in zip(names, images)},
                'questions': {'cell': {'type': 'choice', 'instructions': instructions, 'criteria': options}}}
    content = [{'type': 'input_text', 'text': f'question: {question}'}]
    for index, image in enumerate(images, 1):
        content += [{'type': 'input_text', 'text': f'image_{index}:'},
                    {'type': 'input_image', 'image_url': f'data:image/png;base64,{image}'}]
    return {'model': model, 'input': [{'role': 'user', 'content': content}],
            'questions': [{'type': 'choice', 'name': 'cell', 'instructions': instructions,
                           'choices': [{'value': value, 'description': text} for value, text in options.items()]}]}


def read_answer(name, raw, config):
    """The chosen cell and its probability. Raises ValueError for a refusal or malformed answer."""
    try:
        if name == 'jev':
            if raw['model'] != config['classifiers'][name]['model']:
                raise ValueError(f"model {raw['model']} answered")
            answer = raw['answers']['cell']
            probabilities = dict(answer['probabilities'])
        else:
            answer, = raw['answers']
            if answer['type'] == 'refusal':
                raise ValueError('refused')
            probabilities = {item['value']: item['probability'] for item in answer['probabilities']}
        choice = answer['choice']
        valid = (set(probabilities) == set(cells(config)) and abs(sum(probabilities.values()) - 1) <= 0.05
                 and all(0 <= value <= 1 for value in probabilities.values())
                 and probabilities[choice] >= max(probabilities.values()) - 1e-6)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f'malformed answer: {exc!r}') from exc
    if not valid:
        raise ValueError('choice or probabilities are not valid')
    row, column = cells(config)[choice]
    return {'row': row, 'column': column, 'probability': probabilities[choice]}


def load_key(name):
    variable, path = KEYS[name]
    ct.require_private(path)
    found, _, value = path.read_text().strip().partition('=')
    if found != variable or not value or '\n' in value:
        raise ValueError(f'{path} must contain one line: {variable}=...')
    return value


def post(name, body, key):
    headers = {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json', 'User-Agent': 'advice-runner/1.0'}
    if name == 'jev':
        headers['TypeSafe-Danger-Zone-Images'] = 'true'
    request = urllib.request.Request(URLS[name], data=json.dumps(body).encode(), headers=headers)
    # The python.org build of Python does not use the Mac's certificates by default.
    bundle = '/etc/ssl/cert.pem' if not ssl.get_default_verify_paths().cafile and Path('/etc/ssl/cert.pem').is_file() else None
    try:
        with urllib.request.urlopen(request, timeout=90, context=ssl.create_default_context(cafile=bundle)) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', 'replace')[:500].replace(key, '[key]')
        raise CallFailed(f'HTTP {exc.code}: {detail}') from exc
    except (OSError, ValueError) as exc:
        raise CallFailed(f'no usable response: {exc!r}'.replace(key, '[key]')) from exc


# Ledger

def open_calls():
    HOME.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(HOME / 'classifiers.sqlite', timeout=5)
    db.row_factory = sqlite3.Row
    db.executescript('''
        CREATE TABLE IF NOT EXISTS settings (part TEXT PRIMARY KEY, hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS calls (
            id INTEGER PRIMARY KEY, part TEXT NOT NULL, classifier TEXT NOT NULL, case_id TEXT NOT NULL,
            status TEXT NOT NULL, answer TEXT, reason TEXT, tokens INTEGER, usd REAL NOT NULL, request_hash TEXT NOT NULL,
            raw TEXT, seconds REAL, started_at TEXT NOT NULL, finished_at TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_answer ON calls (part, classifier, case_id) WHERE status IN ('valid', 'invalid');
    ''')
    return db


def settings_hash(config):
    """Everything that shapes a classifier's answer."""
    return digest({key: config[key] for key in ('classifiers', 'grid', 'canvas', 'smallest_side', 'border_rgb',
                                                'classifier_instructions')})


def spent(db):
    return db.execute('SELECT COALESCE(SUM(usd), 0) FROM calls').fetchone()[0]


def ask(db, part, name, entry, case, config, key, cap, send=post):
    """Reserve the largest possible charge, call once, then record the answer and the real charge."""
    settings = config['classifiers'][name]
    rate = settings['usd_per_million_input'] / 1_000_000
    bound = settings['max_tokens'] * rate
    if spent(db) + bound > cap:
        raise ValueError(f'Stopped before a call that could pass the ${cap:.2f} cap')
    body = classifier_request(name, case, config)
    with db:
        call = db.execute("INSERT INTO calls (part, classifier, case_id, status, usd, request_hash, started_at) "
                          "VALUES (?, ?, ?, 'started', ?, ?, ?)", (part, name, entry['id'], bound, digest(body), now())).lastrowid
    start, raw, answer, reason, tokens, usd = time.monotonic(), None, None, None, None, bound
    try:
        raw = send(name, body, key)
        count = (raw.get('usage') or {}).get('input_tokens') if isinstance(raw, dict) else None
        if type(count) is int and count >= 0:
            tokens, usd = count, count * rate
        answer = read_answer(name, raw, config)
        status = 'valid'
    except CallFailed as exc:
        # An HTTP error is not billed. A lost connection might be, so its reservation stays.
        status, reason, usd = 'failed', str(exc), 0 if str(exc).startswith('HTTP') else bound
    except ValueError as exc:
        status, reason = 'invalid', str(exc)
    with db:
        db.execute('UPDATE calls SET status = ?, answer = ?, reason = ?, tokens = ?, usd = ?, raw = ?, seconds = ?, finished_at = ? '
                   'WHERE id = ?', (status, json.dumps(answer), reason, tokens, usd, json.dumps(raw),
                                    round(time.monotonic() - start, 3), now(), call))
    return status, reason


def classify(part, entries, config, cap, send=post, keys=None):
    """Call each classifier once per case. The first answer, valid or not, is final."""
    if config['data_terms_confirmed'] is not True:
        raise ValueError('Set data_terms_confirmed to true in config.json after checking the terms for both providers')
    keys = keys or {name: load_key(name) for name in CLASSIFIERS}
    with closing(open_calls()) as db:
        current, saved = settings_hash(config), db.execute('SELECT hash FROM settings WHERE part = ?', (part,)).fetchone()
        if saved and saved['hash'] != current:
            raise ValueError(f'"{part}" was started with different classifier settings. Use a new name.')
        with db:
            db.execute('INSERT OR IGNORE INTO settings VALUES (?, ?)', (part, current))
        done = {(row['classifier'], row['case_id']) for row in db.execute(
            "SELECT classifier, case_id FROM calls WHERE part = ? AND status IN ('valid', 'invalid')", (part,))}
        todo = [entry for entry in entries if any((name, entry['id']) not in done for name in CLASSIFIERS)]
        for position, (entry, _, case) in enumerate(ct.load_cases(todo), 1):
            for name in CLASSIFIERS:
                if (name, entry['id']) in done:
                    continue
                for wait in (2, 10, None):
                    status, reason = ask(db, part, name, entry, case, config, keys[name], cap, send)
                    if status != 'failed' or wait is None or not reason.startswith(('HTTP 429', 'HTTP 5')):
                        break
                    time.sleep(wait)
                if status == 'failed':
                    raise ValueError(f"{name} {entry['id']} got no answer: {reason}\nRepeat the command to resume.")
                if status == 'invalid':
                    print(f"{name} {entry['id']}: {reason}", flush=True)
            if position % 50 == 0:
                print(f'{position} of {len(todo)} cases, ${spent(db):.4f} spent or reserved', flush=True)
        print(f'"{part}" complete. Total spent or reserved: ${spent(db):.4f}')


def answers(part):
    """{case_id: {classifier: answer or None}} for one part."""
    found = {}
    with closing(open_calls()) as db:
        for row in db.execute("SELECT * FROM calls WHERE part = ? AND status IN ('valid', 'invalid')", (part,)):
            found.setdefault(row['case_id'], {})[row['classifier']] = json.loads(row['answer'])
    return found


# Advice

def true_cell(row, config):
    """Reference cell, for scoring only."""
    width, height = row.get('size', [336, 336])
    left, top, right, bottom = row['answer']
    size = config['grid']
    return (min(size, math.floor((top + bottom) / 2 / height * size) + 1),
            min(size, math.floor((left + right) / 2 / width * size) + 1))


def assign_fakes(entries, seed):
    """Give every case another case's advice: same task, different scan volume, half from each classifier."""
    pick, fakes = random.Random(seed), {}
    for task in sorted({entry['task'] for entry in entries}):
        group = [entry for entry in entries if entry['task'] == task]
        pick.shuffle(group)
        half = (len(group) + task % 2) // 2
        for name, part in (('jev', group[:half]), ('openai', group[half:])):
            for _ in range(10000):
                donors = pick.sample(part, len(part))
                clashes = [i for i, (entry, donor) in enumerate(zip(part, donors)) if entry['volume'] == donor['volume']]
                for i in clashes:
                    j = pick.randrange(len(part))
                    donors[i], donors[j] = donors[j], donors[i]
                if all(entry['volume'] != donor['volume'] for entry, donor in zip(part, donors)):
                    break
            else:
                raise ValueError(f'No valid fake assignment for task {task}')
            fakes.update({entry['id']: {'source': name, 'donor': donor['id']} for entry, donor in zip(part, donors)})
    return fakes


def build_advice(entries, found, config):
    """Advice for every case and condition, without any reference answer."""
    missing = [entry['id'] for entry in entries if set(found.get(entry['id'], {})) != set(CLASSIFIERS)]
    if missing:
        raise ValueError(f'{len(missing)} cases are missing classifier answers')
    fakes = assign_fakes(entries, config['seed'])
    return {entry['id']: {**{name: found[entry['id']][name] for name in CLASSIFIERS},
                          'fake': {**fakes[entry['id']], 'advice': found[fakes[entry['id']]['donor']][fakes[entry['id']]['source']]}}
            for entry in entries}


def advice_for(advice, case_id, condition):
    return advice[case_id]['fake']['advice'] if condition == 'fake' else advice[case_id][condition]


def with_advice(prompt, advice, config):
    """The original prompt with one sentence before the format instruction. No advice means no change."""
    if advice is None:
        return prompt
    if not prompt.endswith(FORMAT):
        raise ValueError('Unexpected prompt format')
    return prompt.removesuffix(FORMAT) + '\n' + config['advice_sentence'].format(**advice) + FORMAT
