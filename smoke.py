"""Test a clean database and the bundled dashboard without starting workers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from urllib.request import urlopen
import desk

def check():
    previous = desk.HOME, desk.URL
    try:
        with TemporaryDirectory() as folder:
            desk.HOME = Path(folder)
            desk.init()
            with desk.ExclusiveServer(('127.0.0.1', 0), desk.Handler) as server:
                desk.URL = 'http://127.0.0.1:' + str(server.server_port)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    for path in ('/', '/static/js/app.js', '/static/js/layout.js',
                                 '/static/css/layout.css', '/static/js/messages.js'):
                        with urlopen(desk.URL + path, timeout=10) as response:
                            if response.status != 200 or not response.read():
                                raise RuntimeError('Missing asset ' + path)
                finally:
                    server.shutdown()
                    thread.join()
    finally:
        desk.HOME, desk.URL = previous
    print('Clean database and dashboard assets OK')

if __name__ == '__main__':
    check()
