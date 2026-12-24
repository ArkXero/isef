"""Host-side preparation, isolated inference, and scoring for MedSG-Bench."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import uuid
import zipfile


ROOT = Path(__file__).resolve().parent
ASSETS = Path(os.environ.get('ISEF_AGENT_HOME', Path.home() / 'Library/Application Support/ISEF/agent_benchmark')).resolve()
IMAGE = 'isef-medsg-agent:local'
MODEL_FILES = {
    'Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf': 'model.gguf',
    'mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf': 'projector.gguf',
}
TASKS = list(range(1, 9))
SOURCES = json.loads((ROOT / 'sources.json').read_text())


def verify_file(path, spec):
    if not path.is_file() or path.stat().st_size != spec['size']:
        return False
    if 'sha256' in spec:
        with path.open('rb') as source:
            return hashlib.file_digest(source, 'sha256').hexdigest() == spec['sha256']
    header = f"blob {spec['size']}\0".encode()
    return hashlib.sha1(header + path.read_bytes()).hexdigest() == spec['git_blob_sha1']


def asset_stamp(path):
    stat = path.stat()
    return [stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns]


def prepare_asset(relative, spec):
    path = ASSETS / relative
    if not verify_file(path, spec):
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + '.download')
        subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error', '--retry', '3',
                        spec['url'], '--output', str(partial)], check=True)
        if not verify_file(partial, spec):
            raise ValueError(f'Download checksum mismatch for {relative}')
        partial.replace(path)
    return relative, asset_stamp(path)


def prepare():
    with ThreadPoolExecutor(max_workers=4) as pool:
        stamps = dict(pool.map(lambda item: prepare_asset(*item), SOURCES.items()))
    write_json(ASSETS / 'verified.json', stamps)
    subprocess.run(['docker', 'build', '-t', IMAGE, str(ROOT)], check=True)
    doctor()


def require_assets():
    stamps_file = ASSETS / 'verified.json'
    if not stamps_file.is_file():
        raise ValueError('Run benchmark.py prepare to verify the locally staged assets.')
    stamps = json.loads(stamps_file.read_text())
    for relative in SOURCES:
        path = ASSETS / relative
        if not path.is_file() or asset_stamp(path) != stamps.get(relative):
            raise ValueError(f'Asset missing or changed: {relative}. Run benchmark.py prepare.')


def container_args(image):
    proxies = ['HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'FTP_PROXY', 'NO_PROXY']
    environment = [option for name in proxies for key in (name, name.lower()) for option in ('--env', f'{key}=')]
    return [
        'docker', 'run', '--rm', '--pull=never', '-i', '--network', 'none',
        '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
        '--pids-limit', '128', '--user', '65534:65534',
        *environment,
        image,
    ]


def image_members(archive, task):
    prefix = f'Task{task}/'
    return {name[len(prefix):]: name for name in archive.namelist()
            if name.startswith(prefix) and name.endswith('.png') and '/' not in name[len(prefix):]}


def image_name(path):
    # The release includes both relative paths and the authors' absolute workstation paths.
    return PurePosixPath(path).name


def load_rows(task):
    return json.loads((ASSETS / 'medsg' / f'Task{task}.json').read_text())


def doctor():
    require_assets()
    with tempfile.TemporaryDirectory() as folder, socket.socket() as listener:
        canary = Path(folder) / 'scorer.json'
        canary.write_text('host-only canary')
        listener.bind(('0.0.0.0', 0))
        listener.listen()
        subprocess.run(container_args(IMAGE) + ['--probe', str(canary), str(listener.getsockname()[1])],
                       check=True, timeout=30)
    total = 0
    for task in TASKS:
        rows = load_rows(task)
        with zipfile.ZipFile(ASSETS / 'medsg' / f'Task{task}.zip') as archive:
            members = image_members(archive, task)
            missing = {image_name(path) for row in rows for path in row['images']} - members.keys()
            if missing:
                raise ValueError(f'Task {task} has {len(missing)} missing image references')
        total += len(rows)
        print(f'Task {task}: {len(rows)} cases with local images')
    print(f'Ready: {total} cases across {len(TASKS)} tasks. Assets: {ASSETS}')


def agent_input(row, archive, members):
    images = []
    for path in row['images']:
        image = archive.read(members[image_name(path)])
        if image[:8] != b'\x89PNG\r\n\x1a\n' or image[12:16] != b'IHDR':
            raise ValueError('Invalid image in the pinned PNG archive')
        # Keep pixel data, remove text and EXIF metadata from the transmitted PNG.
        png = bytearray(image[:8])
        position = 8
        while position < len(image):
            size, kind = struct.unpack_from('>I4s', image, position)
            end = position + size + 12
            if kind in {b'IHDR', b'PLTE', b'tRNS', b'IDAT', b'IEND'}:
                png.extend(image[position:end])
            position = end
        images.append('data:image/png;base64,' + base64.b64encode(png).decode('ascii'))
    return {'question': row['question'], 'images': images}


def score(response, row):
    if not isinstance(response, str):
        return None
    try:
        box = json.loads(response)
    except ValueError:
        return None
    if not isinstance(box, list) or len(box) != 4 or any(type(v) is not int or not 0 <= v <= 1000 for v in box):
        return None
    width, height = row.get('size', [336, 336])
    px1, py1, px2, py2 = [value * dimension / 1000 for value, dimension in zip(box, (width, height) * 2)]
    if px1 >= px2 or py1 >= py2:
        return None
    tx1, ty1, tx2, ty2 = row['answer']
    intersection = max(0, min(px2, tx2) - max(px1, tx1)) * max(0, min(py2, ty2) - max(py1, ty1))
    union = (px2 - px1) * (py2 - py1) + (tx2 - tx1) * (ty2 - ty1) - intersection
    return intersection / union if union > 0 else 0.0


def write_json(path, value):
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as writer:
        json.dump(value, writer, indent=2)
        writer.write('\n')
    Path(writer.name).replace(path)


def read_worker(process):
    line = process.stdout.readline()
    if not line:
        raise RuntimeError('Agent container exited before returning a record. Read container.log and resume.')
    return json.loads(line)


def report(db, plan, folder):
    rows = db.execute('SELECT task_number, row_index, task, response, error, iou, latency, usage, finish_reason '
                      'FROM outcomes ORDER BY task_number, row_index').fetchall()
    for row in rows:
        if row['usage'] is not None:
            row['usage'] = json.loads(row['usage'])
    metrics = {}
    for number, count in plan['counts'].items():
        outcomes = [row for row in rows if str(row['task_number']) == number]
        n = len(outcomes)
        scores = [row['iou'] or 0.0 for row in outcomes]
        metrics[number] = {
            'planned': count, 'collected': n, 'valid': sum(row['iou'] is not None for row in outcomes),
            'agent_errors': sum(row['error'] is not None for row in outcomes),
            'mean_iou': sum(scores) / n if n else None,
            **{f'acc@{minimum}': sum(score >= minimum for score in scores) / n if n else None
               for minimum in (0.3, 0.5, 0.7)},
        }
    write_json(folder / 'predictions.json', rows)
    write_json(folder / 'metrics.json', {'purpose': plan['purpose'], 'metrics': metrics})


def run(args):
    require_assets()
    numbers = sorted(set(args.task or TASKS))
    rows = {number: load_rows(number) for number in numbers}
    limit = 1 if args.smoke else args.limit
    selected = {number: cases[:limit] for number, cases in rows.items()}
    image = subprocess.check_output(['docker', 'image', 'inspect', IMAGE, '--format', '{{.Id}}'], text=True).strip()
    plan = {
        'purpose': 'smoke' if args.smoke else 'baseline',
        'counts': {str(number): len(cases) for number, cases in selected.items()},
        'image_id': image,
        'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'assets': SOURCES,
    }
    run_id = args.run_id or ('smoke' if args.smoke else 'baseline')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', run_id):
        raise ValueError('Run ID must use up to 64 letters, digits, hyphens, or underscores.')
    folder = ASSETS / 'runs' / run_id
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / 'run.sqlite', timeout=1)) as db:
        db.row_factory = lambda cursor, values: dict(zip((column[0] for column in cursor.description), values))
        db.executescript('''
            CREATE TABLE IF NOT EXISTS plan (id INTEGER PRIMARY KEY CHECK (id = 1), details TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS outcomes (
                task_number INTEGER NOT NULL, row_index INTEGER NOT NULL, task TEXT NOT NULL,
                response TEXT, error TEXT, iou REAL, latency REAL, usage TEXT, finish_reason TEXT,
                recorded_at TEXT NOT NULL, PRIMARY KEY (task_number, row_index)
            );
        ''')
        # Keep one runner per ledger across the individual SQLite outcome commits.
        with (folder / 'runner.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            previous = db.execute('SELECT details FROM plan WHERE id = 1').fetchone()
            if previous and json.loads(previous['details']) != plan:
                raise ValueError('Run settings have changed. Choose a new --run-id.')
            with db:
                db.execute('INSERT OR IGNORE INTO plan VALUES (1, ?)', (json.dumps(plan),))
            write_json(folder / 'plan.json', plan)
            finished = {(row['task_number'], row['row_index']) for row in db.execute('SELECT task_number, row_index FROM outcomes')}
            try:
                if len(finished) < sum(plan['counts'].values()):
                    collect(db, image, selected, finished, folder)
            finally:
                report(db, plan, folder)
    print(f'Results: {folder}')


def collect(db, image, selected, finished, folder):
    command = container_args(image)
    name = f'isef-medsg-{uuid.uuid4().hex[:12]}'
    command[2:2] = ['--name', name]
    for local, remote in MODEL_FILES.items():
        command[-1:-1] = ['--mount', f'type=bind,src={ASSETS / "models" / local},dst=/models/{remote},readonly']
    with (folder / 'container.log').open('a') as log:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True)
        try:
            if read_worker(process) != {'ready': True}:
                raise RuntimeError('Unexpected agent handshake')
            for task, rows in selected.items():
                with zipfile.ZipFile(ASSETS / 'medsg' / f'Task{task}.zip') as archive:
                    members = image_members(archive, task)
                    for index, row in enumerate(rows):
                        if (task, index) in finished:
                            continue
                        request = agent_input(row, archive, members)
                        process.stdin.write(json.dumps(request) + '\n')
                        process.stdin.flush()
                        result = read_worker(process)
                        response = result.get('response')
                        iou = score(response, row)
                        with db:
                            db.execute('INSERT INTO outcomes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (
                                task, index, row['task'], response, result.get('error'), iou,
                                result['latency_seconds'], json.dumps(result.get('usage')),
                                result.get('finish_reason'), datetime.now(timezone.utc).isoformat(),
                            ))
                        print(f'Task {task} {index + 1}/{len(rows)} recorded', flush=True)
                        if result.get('error'):
                            raise RuntimeError(f'Agent error saved for task {task} row {index}. See predictions.json and container.log.')
            process.stdin.close()
            if process.wait(timeout=20):
                raise RuntimeError('Agent container exited unsuccessfully. See container.log.')
        finally:
            if not process.stdin.closed:
                process.stdin.close()
            process.stdout.close()
            if process.poll() is None:
                subprocess.run(['docker', 'rm', '-f', name], stdout=log, stderr=log, timeout=20, check=False)
                process.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('prepare', help='Download and verify public assets, then build the offline image')
    commands.add_parser('doctor', help='Check the asset inventory and container isolation')
    command = commands.add_parser('run', help='Run or resume a baseline and write scored outputs')
    command.add_argument('--task', type=int, choices=TASKS, action='append', help='Select tasks by number; repeat as needed')
    command.add_argument('--limit', type=int, help='Use only the first N rows per selected task')
    command.add_argument('--run-id', help='Name this run and its resumable ledger')
    command.add_argument('--smoke', action='store_true', help='Run one case per task under a separate run ID')
    args = parser.parse_args()
    if args.command == 'run' and args.limit is not None and (args.limit <= 0 or args.smoke):
        command.error('--limit must be positive and cannot be combined with --smoke')
    try:
        if args.command == 'prepare':
            prepare()
        elif args.command == 'doctor':
            doctor()
        else:
            run(args)
    except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
