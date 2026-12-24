"""One-case-per-model transport and allowance probe; not a benchmark run."""
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import benchmark

MODELS = [('codex', 'gpt-6.3-astra'), ('codex', 'gpt-6.2-sol'),
          ('codex', 'gpt-6.1-terra'), ('codex', 'gpt-6-luna'),
          ('claude', 'claude-opus-5-6'), ('claude', 'claude-sonnet-5-6'),
          ('claude', 'claude-sonnet-5-5'), ('claude', 'claude-haiku-5-5')]
FORMAT = ('\nReturn one JSON array [x1,y1,x2,y2] and nothing else. '
          'Use integer coordinates from 0 to 1000, scaled separately across the width '
          'and height of the requested target image. Give the top-left and bottom-right corners.')


def main():
    benchmark.require_assets()
    output = benchmark.ASSETS / 'runs' / ('cloud-probe-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    output.mkdir(parents=True, exist_ok=False)
    row = benchmark.load_rows(1)[0]
    with zipfile.ZipFile(benchmark.ASSETS / 'medsg/Task1.zip') as archive:
        case = benchmark.agent_input(row, archive, benchmark.image_members(archive, 1))
    plan = {'purpose': 'transport and usage smoke only; not benchmark evidence', 'task': 1, 'row_index': 0,
            'models': MODELS, 'source': benchmark.SOURCES['medsg/Task1.json'],
            'prompt_sha256': hashlib.sha256((case['question'] + FORMAT).encode()).hexdigest(),
            'probe_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'versions': {name: subprocess.check_output([name, '--version'], text=True).strip() for name in ('codex', 'claude')}}
    benchmark.write_json(output / 'plan.json', plan)
    for provider, model in MODELS:
        print(f'Checking {model}', flush=True)
        with tempfile.TemporaryDirectory(prefix='medsg-probe-') as temp:
            temp_path = Path(temp)
            if provider == 'codex':
                images = []
                for i, data in enumerate(case['images']):
                    path = temp_path / f'image-{i}.png'
                    path.write_bytes(base64.b64decode(data.split(',', 1)[1]))
                    images.extend(['--image', str(path)])
                cmd = ['codex', 'exec', '--ignore-user-config', '--ephemeral', '--skip-git-repo-check',
                       '--sandbox', 'read-only', '--disable', 'shell_tool', '--disable', 'unified_exec',
                       '-c', 'web_search="disabled"',
                       '-c', 'project_doc_max_bytes=0', '--json', '--model', model, *images, '-']
                payload = case['question'] + FORMAT
            else:
                cmd = ['claude', '-p', '--safe-mode', '--strict-mcp-config', '--tools', '',
                       '--no-session-persistence', '--model', model, '--input-format', 'stream-json',
                       '--output-format', 'stream-json', '--verbose']
                content = [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png',
                            'data': img.split(',', 1)[1]}} for img in case['images']]
                content.append({'type': 'text', 'text': case['question'] + FORMAT})
                payload = json.dumps({'type': 'user', 'message': {'role': 'user', 'content': content}}) + '\n'
            start = time.monotonic()
            try:
                result = subprocess.run(cmd, input=payload, text=True, capture_output=True, cwd=temp,
                                        timeout=240, check=False)
                record = {'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
            except subprocess.TimeoutExpired:
                record = {'error': 'timeout after 240 seconds'}
            record.update(provider=provider, requested_model=model, seconds=round(time.monotonic()-start, 2),
                          recorded_at=datetime.now(timezone.utc).isoformat())
            benchmark.write_json(output / f'{model}.json', record)
            print(f"  exit={record.get('returncode', 'timeout')} seconds={record['seconds']}", flush=True)
    print(f'Probe saved: {output}', flush=True)


if __name__ == '__main__':
    main()
