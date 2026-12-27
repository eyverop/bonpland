"""The page in a normal browser over the real storage: python server.py FOLDER [LANGUAGE] [PORT]. Only for tests."""
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from store import NotesError, Store  # noqa: E402
if os.environ.get('BONPLAND_TEST_NOTES'):
    from native import Store

folder, language, port = Path(sys.argv[1]), *(sys.argv[2:] + ['en_US', '8391'][len(sys.argv) - 2:])
store = Store(folder / 'data', downloads=folder / 'Downloads')
BRIDGE = '''<script>
window.__sent = [];
window.__post = (text) => {
  const { id, name, args } = JSON.parse(text);
  window.__sent.push(name);
  fetch("/call", { method: "POST", body: text, keepalive: text.length < 60000 }).then(async (reply) => window.__notes.reply(id, reply.ok, await reply.json()), (error) => window.__notes.reply(id, false, String(error)));
};
</script>'''


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, data, mime='application/json', status=200):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path, _, query = self.path.partition('?')
        if path == '/':
            page = (HERE.parent / 'index.html').read_text(encoding='utf-8')
            # The bridge of the tests is not in the policy of the page, and calls this server.
            page = re.sub("script-src '[^']+'", "script-src 'unsafe-inline'; connect-src 'self'", page).replace('<script>', BRIDGE + '<script>', 1)
            return self.send(page.encode(), 'text/html; charset=utf-8')
        if path.startswith('/file/'):
            mime, file = store.picture(path[6:], bool(query))
            return self.send(Path(file).read_bytes(), mime)
        self.send(b'', status=404)

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        name, args = request['name'], request['args']
        try:
            if name in ('strip', 'look', 'closed', 'stay', 'open_link', 'open_attachment', 'licences', 'zoom', 'copy'):
                result = None
            elif name in ('choose_open', 'choose_save', 'clipboard_image'):
                result = json.loads((folder / f'{name}.json').read_text(encoding='utf-8'))
            else:
                result = store.call(name, args)
            if name == 'start':
                result |= {'language': language, 'dark': False, 'insets': {'left': 78, 'right': 8}}
            self.send(json.dumps(result).encode())
        except NotesError as error:
            self.send(json.dumps(str(error)).encode(), status=400)


print('ready', flush=True)
HTTPServer(('127.0.0.1', int(port)), Handler).serve_forever()
