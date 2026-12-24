"""Container-side inference. The host supplies only the current case, over stdin."""
import errno
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


BASE_URL = 'http://127.0.0.1:8080'
LOCAL_HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
MODEL = '/models/model.gguf'
PROJECTOR = '/models/projector.gguf'
FORMAT = (
    '\nReturn one JSON array [x1,y1,x2,y2] and nothing else. '
    'Use integer coordinates from 0 to 1000, scaled separately across the width '
    'and height of the requested target image. Give the top-left and bottom-right corners.'
)
BOX_SCHEMA = {
    'type': 'array', 'minItems': 4, 'maxItems': 4,
    'items': {'type': 'integer', 'minimum': 0, 'maximum': 1000},
}


def socket_blocked(address):
    try:
        with socket.create_connection(address, timeout=2):
            return False
    except OSError as exc:
        return exc.errno in {errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EACCES, errno.EPERM}


def only_loopback():
    # The kernel can list inactive tunnel devices even in Docker's none network.
    interfaces = Path('/sys/class/net')
    up_flag = 1
    return {name for _, name in socket.if_nameindex()
            if int((interfaces / name / 'flags').read_text(), 16) & up_flag} == {'lo'}


def probe(canary, port):
    try:
        Path('/isef-write-probe').touch()
        readonly = False
    except OSError as exc:
        readonly = exc.errno == errno.EROFS
    report = {
        'only_loopback': only_loopback(),
        'external_socket_blocked': socket_blocked(('1.1.1.1', 443)),
        'host_socket_blocked': socket_blocked(('192.168.65.1', int(port))),
        'host_file_hidden': not Path(canary).exists(),
        'readonly_root': readonly,
    }
    print(json.dumps(report))
    return 0 if all(report.values()) else 1


def wait_for_server(server):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline and server.poll() is None:
        try:
            with LOCAL_HTTP.open(f'{BASE_URL}/health', timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError('llama-server did not become ready. See the container log.')


def infer(case):
    content = [{'type': 'image_url', 'image_url': {'url': image}} for image in case['images']]
    content.append({'type': 'text', 'text': case['question'] + FORMAT})
    payload = {
        'messages': [{'role': 'user', 'content': content}],
        'temperature': 0,
        'seed': 42,
        'max_tokens': 128,
        'cache_prompt': False,
        'stream': False,
        'response_format': {'type': 'json_schema', 'schema': BOX_SCHEMA},
    }
    request = urllib.request.Request(
        f'{BASE_URL}/v1/chat/completions', json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json'},
    )
    start = time.monotonic()
    try:
        with LOCAL_HTTP.open(request, timeout=300) as response:
            result = json.load(response)
        choice = result['choices'][0]
        record = {
            'response': choice['message']['content'], 'usage': result.get('usage'),
            'finish_reason': choice.get('finish_reason'),
        }
    except urllib.error.HTTPError as exc:
        record = {'error': f'HTTP {exc.code}: {exc.read(4096).decode(errors="replace")}'}
    except (OSError, ValueError, KeyError, IndexError) as exc:
        record = {'error': str(exc)}
    return {**record, 'latency_seconds': round(time.monotonic() - start, 3)}


def main():
    if sys.argv[1:2] == ['--probe']:
        return probe(*sys.argv[2:])
    if not only_loopback():
        raise RuntimeError('Agent must run with only a loopback network interface.')
    command = [
        '/app/llama-server', '--host', '127.0.0.1', '--port', '8080',
        '-m', MODEL, '--mmproj', PROJECTOR, '--no-mmproj-offload',
        '-c', '16384', '-np', '1', '-t', '8', '-tb', '8', '-ngl', '0', '--no-ui',
    ]
    server = subprocess.Popen(command, stdout=sys.stderr)
    try:
        wait_for_server(server)
        print(json.dumps({'ready': True}))
        for line in sys.stdin:
            print(json.dumps(infer(json.loads(line))))
    finally:
        if server.poll() is None:
            server.terminate()
            server.wait(timeout=10)
    return 0


if __name__ == '__main__':
    sys.exit(main())
