import base64
import io
import json
import socket
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path


def png_chunk(name, data):
    content = name + data
    return struct.pack('>I', len(data)) + content + struct.pack('>I', zlib.crc32(content))


class BenchmarkTests(unittest.TestCase):
    def test_agent_input_contains_only_question_and_image_bytes(self):
        from benchmark import agent_input

        header = png_chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 0, 0, 0, 0))
        pixels = png_chunk(b'IDAT', zlib.compress(b'\0\xff'))
        end = png_chunk(b'IEND', b'')
        metadata = png_chunk(b'tEXt', b'annotation\0known answer')
        image = b'\x89PNG\r\n\x1a\n' + header + metadata + pixels + end
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as output:
            output.writestr('Task1/reference-bearing-name.png', image)
        row = {
            'question': 'Locate the change.',
            'answer': [10, 20, 30, 40],
            'images': ['/original/path/reference-bearing-name.png'],
            'additional_info': 'answer canary',
        }
        with zipfile.ZipFile(archive) as source:
            payload = agent_input(row, source, {'reference-bearing-name.png': 'Task1/reference-bearing-name.png'})
        self.assertEqual(set(payload), {'question', 'images'})
        self.assertEqual(payload['question'], 'Locate the change.')
        self.assertTrue(payload['images'][0].startswith('data:image/png;base64,'))
        self.assertNotIn('reference-bearing-name', json.dumps(payload))
        self.assertEqual(base64.b64decode(payload['images'][0].split(',', 1)[1]),
                         b'\x89PNG\r\n\x1a\n' + header + pixels + end)

    def test_scoring_uses_released_target_dimensions(self):
        from benchmark import score

        self.assertEqual(score('[100, 100, 900, 900]', {'answer': [20, 10, 180, 90], 'size': [200, 100]}), 1)
        self.assertAlmostEqual(score('[0, 0, 500, 500]', {'answer': [0, 0, 336, 336]}), 0.25)
        self.assertIsNone(score('[0, 0, 1001, 500]', {'answer': [0, 0, 100, 100]}))

    def test_docker_probe_rejects_egress_and_host_reads(self):
        from benchmark import container_args

        with tempfile.TemporaryDirectory() as work:
            canary = Path(work) / 'scorer.json'
            canary.write_text('answer key')
            with socket.socket() as listener:
                listener.bind(('0.0.0.0', 0))
                listener.listen()
                result = subprocess.run(
                    container_args('isef-medsg-agent:local') + ['--probe', str(canary), str(listener.getsockname()[1])],
                    capture_output=True, text=True, check=True, timeout=30,
                )
        observed = json.loads(result.stdout)
        self.assertTrue(all(observed.values()), observed)
        self.assertEqual(set(observed), {'only_loopback', 'external_socket_blocked', 'host_socket_blocked', 'host_file_hidden', 'readonly_root'})


if __name__ == '__main__':
    unittest.main()
