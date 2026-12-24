"""Fake Claude and OpenAI endpoints. Every request is printed so the host can inspect it."""
import gzip
import json
import os
from pathlib import Path
import ssl
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BOX = '[100,100,200,200]'
LOG = threading.Lock()
USAGE = {'input_tokens': 1, 'output_tokens': 1}


def record(entry):
    with LOG:
        sys.stdout.write(json.dumps(entry) + '\n')
        sys.stdout.flush()


def claude_events(model):
    message = {'id': 'msg_mock', 'type': 'message', 'role': 'assistant', 'model': model, 'content': [],
               'stop_reason': None, 'stop_sequence': None, 'usage': USAGE}
    return [
        {'type': 'message_start', 'message': message},
        {'type': 'content_block_start', 'index': 0, 'content_block': {'type': 'text', 'text': ''}},
        {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': BOX}},
        {'type': 'content_block_stop', 'index': 0},
        {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn', 'stop_sequence': None}, 'usage': USAGE},
        {'type': 'message_stop'},
    ]


def codex_events(model):
    item = {'type': 'message', 'id': 'item_mock', 'role': 'assistant', 'status': 'completed',
            'content': [{'type': 'output_text', 'text': BOX, 'annotations': []}]}
    response = {'id': 'resp_mock', 'object': 'response', 'model': model, 'output': []}
    usage = {**USAGE, 'total_tokens': 2, 'input_tokens_details': {'cached_tokens': 0},
             'output_tokens_details': {'reasoning_tokens': 0}}
    return [
        {'type': 'response.created', 'response': {**response, 'status': 'in_progress'}},
        {'type': 'response.output_item.done', 'output_index': 0, 'item': item},
        {'type': 'response.completed', 'response': {**response, 'status': 'completed', 'output': [item], 'usage': usage}},
    ]


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def reply(self, status, kind, body):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        record({'method': 'GET', 'path': self.path})
        if self.path.endswith('/accounts/check'):
            account = {'id': 'mock', 'workspace_backend_origin': 'https://chatgpt.com', 'account_routing_override': 'NO_CONSTRAINT'}
            self.reply(200, 'application/json', json.dumps({'accounts': [account], 'default_account_id': 'mock'}).encode())
        elif self.headers.get('Upgrade'):
            # Refuse the WebSocket so Codex sends the same request over HTTP.
            self.reply(426, 'application/json', b'{}')
        else:
            self.reply(404, 'application/json', b'{}')

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        encoding = self.headers.get('Content-Encoding', '')
        if encoding == 'gzip':
            raw = gzip.decompress(raw)
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        record({'method': 'POST', 'path': self.path, 'encoding': encoding, 'body': body})
        route = self.path.split('?')[0]
        if body and route.endswith('/v1/messages'):
            events = claude_events(body.get('model'))
        elif body and route.endswith('/responses'):
            events = codex_events(body.get('model'))
        else:
            self.reply(404, 'application/json', b'{}')
            return
        stream = ''.join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events)
        self.reply(200, 'text/event-stream', stream.encode())


if __name__ == '__main__':
    # Also answer as https://chatgpt.com, so Codex can be checked with its live configuration.
    pem = Path('/dev/shm/mock.pem')
    pem.write_text(os.environ['MOCK_PEM'])
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(pem)
    secure = ThreadingHTTPServer(('0.0.0.0', 443), Handler)
    secure.socket = context.wrap_socket(secure.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=secure.serve_forever, daemon=True).start()
    ThreadingHTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
