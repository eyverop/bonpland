"""Run the same Python cases over a private pipe to the native test binary."""
import inspect
import json
import os
from pathlib import Path
import subprocess

from store import NotesError, Store as Reference


class Rows(list):
    def fetchone(self):
        return self[0] if self else None


class Store:
    def __init__(self, folder, downloads=None):
        self.db = self
        self.process = subprocess.Popen(
            [os.environ['BONPLAND_TEST_NOTES'], '--test-store', folder, downloads or Path(folder) / 'Downloads'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
        self.response()

    def response(self):
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError(f'Native store exited with {self.process.wait()}')
        success, value = json.loads(line)
        if not success:
            raise NotesError(value)
        return value

    def call(self, name, args):
        print(json.dumps(dict(name=name, args=args), ensure_ascii=False), file=self.process.stdin, flush=True)
        return self.response()

    def __getattr__(self, method):
        if not method.startswith('do_'):
            raise AttributeError(method)
        signature = inspect.signature(getattr(Reference, method))

        def invoke(*args, **kwargs):
            values = signature.bind(self, *args, **kwargs).arguments
            values.pop('self')
            values.update(values.pop('rest', {}))
            return self.call(method[3:], values)
        return invoke

    def close(self):
        if not self.process.stdin.closed:
            self.process.stdin.close()
            self.process.wait(timeout=10)
            self.process.stdout.close()

    def __enter__(self):
        self.call('_begin', {})

    def __exit__(self, error, *_):
        self.call('_rollback' if error else '_commit', {})

    def execute(self, sql, values=()):
        rows = self.call('_sql', dict(sql=sql, values=values))
        return Rows(tuple(row.values()) for row in rows)

    def write(self, identifier, blocks):
        self.call('_write', dict(identifier=identifier, blocks=blocks))

    def clean(self):
        self.call('_clean', {})

    def templates(self):
        return self.call('_templates', {})

    def file(self, identifier):
        return self.call('_file', dict(id=identifier))

    def picture(self, identifier, small):
        return self.call('_picture', dict(id=identifier, small=small))
