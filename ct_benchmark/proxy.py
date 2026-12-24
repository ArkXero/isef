"""CONNECT-only proxy. It reaches port 443 on the hosts named in argv and nothing else."""
import json
import select
import socket
import sys
import threading

ALLOWED = set(sys.argv[1:])
LOG = threading.Lock()


def log(target, allowed):
    with LOG:
        print(json.dumps({'target': target, 'allowed': allowed}), flush=True)


def handle(client):
    with client:
        client.settimeout(30)
        head = b''
        while b'\r\n\r\n' not in head:
            data = client.recv(4096)
            if not data or len(head) > 16384:
                return
            head += data
        head, early = head.split(b'\r\n\r\n', 1)
        parts = head.split(b'\r\n', 1)[0].decode('latin-1').split(' ')
        target = parts[1][:200] if len(parts) == 3 else 'malformed'
        host, _, port = target.rpartition(':')
        allowed = parts[0] == 'CONNECT' and port == '443' and host.lower() in ALLOWED
        log(target, allowed)
        if not allowed:
            client.sendall(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            return
        try:
            upstream = socket.create_connection((host, 443), timeout=30)
        except OSError:
            client.sendall(b'HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            return
        with upstream:
            client.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
            if early:
                upstream.sendall(early)
            client.settimeout(None)
            upstream.settimeout(None)
            while True:
                ready, _, _ = select.select([client, upstream], [], [], 900)
                if not ready:
                    return
                for source in ready:
                    data = source.recv(65536)
                    if not data:
                        return
                    (upstream if source is client else client).sendall(data)


def serve(client):
    try:
        handle(client)
    except OSError:
        pass


def main():
    with socket.create_server(('0.0.0.0', 3128), backlog=64) as server:
        while True:
            client, _ = server.accept()
            threading.Thread(target=serve, args=(client,), daemon=True).start()


if __name__ == '__main__':
    main()
