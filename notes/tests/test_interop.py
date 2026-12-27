"""Commit with either host, reopen in the other and verify every table and file."""
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from store import Store as Python
from native import Store as Rust


def snapshot(home):
    with sqlite3.connect(home / 'notes.db') as db:
        names = ['folders', 'notes', 'refs', 'files', 'drafts', 'state']
        records = {name: db.execute(f'SELECT * FROM {name} ORDER BY 1,2,3').fetchall() for name in names if name != 'state'}
        records['state'] = db.execute('SELECT * FROM state ORDER BY key').fetchall()
    records['files on disk'] = {str(p.relative_to(home)): p.read_bytes() for folder in ('files', 'templates')
                                for p in (home / folder).iterdir()}
    return records


@unittest.skipUnless(os.environ.get('BONPLAND_TEST_NOTES'), 'needs the native test driver')
class Compatibility(unittest.TestCase):
    def test_round_trip(self):
        for writer, reader in ((Python, Rust), (Rust, Python)):
            with self.subTest(writer=writer.__module__), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp) / 'data'
                text = Path(tmp) / 'todo.txt'
                text.write_bytes('café\r\n'.encode('utf-16'))
                db = writer(home)
                self.addCleanup(db.db.close)
                self.assertTrue(db.do_start()['new'])
                self.assertEqual(db.db.execute('PRAGMA user_version').fetchone()[0], 1)
                self.assertEqual(db.db.execute('PRAGMA journal_mode').fetchone()[0], 'wal')
                self.assertEqual(db.db.execute('PRAGMA synchronous').fetchone()[0], 2)
                folder = db.do_folder_create('Árbol')
                image = db.do_attach('a.png', data='iVBORw0KGgo=')
                blocks = [{'style': 'title', 'runs': [{'text': 'Å Straße #Café 🐈'}]},
                          {'style': 'image', 'name': image['name'], 'file': image['id']}]
                detail = db.do_create(folder, blocks)
                key = detail['identifier']
                db.do_session({'tabs': [{'id': key}], 'active': key})
                db.do_file_open('tab', str(text))
                db.do_file_draft('tab', 'unsaved\n')
                db.db.close()
                before = snapshot(home)
                db = reader(home)
                self.addCleanup(db.db.close)
                self.assertFalse(db.do_start()['new'])
                self.assertEqual(db.do_detail(key), detail)
                self.assertEqual(db.do_list('search', query='strasse tag:cafe folder:arbol')['total'], 1)
                self.assertEqual(db.do_file_load('tab')['text'], 'unsaved\n')
                self.assertEqual(before, snapshot(home))
                db.do_pin(key, True)
                db.do_save(key, blocks + [{'style': 'body', 'runs': [{'text': 'two 日本'}]}])
                db.db.close()
                after = snapshot(home)
                db = writer(home)
                self.addCleanup(db.db.close)
                self.assertTrue(db.do_detail(key)['pinned'])
                self.assertEqual(db.do_detail(key)['blocks'][-1]['runs'][0]['text'], 'two 日本')
                self.assertEqual(after, snapshot(home))
                db.db.close()
