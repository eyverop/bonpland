"""python3 -m unittest discover notes/tests"""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import store as module
from search import compile_query, ms
from store import NotesError, Store, to_markdown

NATIVE = os.environ.get('BONPLAND_TEST_NOTES')
if NATIVE:
    from native import Store


def line(style, text, **more):
    return {'style': style, 'runs': [{'text': text}] if text else [], **more}


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.folder.cleanup)
        self.home = Path(self.folder.name)
        self.open()

    def open(self):
        self.store = Store(self.home / 'data', self.home / 'Downloads')
        self.addCleanup(self.store.db.close)

    def note(self, title, *blocks, folder=None):
        return self.store.do_create(folder, [line('title', title), *blocks])['identifier']

    def titles(self, view='search', **args):
        return [row['title'] for row in self.store.do_list(view, **args)['items']]


class Search(Base):
    def setUp(self):
        super().setUp()
        work = self.store.do_folder_create('Work Notes')
        self.a = self.note('Canción de otoño', line('body', 'Una idea #Música y https://example.com.'), folder=work)
        self.b = self.note('Groceries', line('checklist', 'Eggs', checked=True), line('checklist', 'Milk'))
        self.c = self.note('Done list', line('checklist', 'One', checked=True), line('body', 'meet at 10:30 #work'))
        self.d = self.note('购物清单', {'style': 'table', 'rows': [[[{'text': 'Price'}], [{'text': '牛奶'}]]]})
        self.store.do_pin(self.b, True)

    def test_language(self):
        year = datetime.now().year
        for query, expected in {
            'cancion': {'Canción de otoño'}, 'OTOÑO idea': {'Canción de otoño'}, 'tag:musica': {'Canción de otoño'}, 'tag:#Música': {'Canción de otoño'},
            'folder:"work notes"': {'Canción de otoño'}, 'checklist:open': {'Groceries'}, 'checklist:done': {'Done list'}, 'has:checklist -pinned': {'Done list'},
            'pinned OR tag:work': {'Groceries', 'Done list'}, 'NOT has:checklist': {'Canción de otoño', '购物清单'}, '10:30': {'Done list'}, '牛奶 has:table': {'购物清单'},
            'has:link': {'Canción de otoño'}, '(pinned OR tag:work) checklist:done': {'Done list'}, 'title:eggs': set(), 'body:eggs': {'Groceries'}, 'body:groceries': set(),
            'words:>4': {'Canción de otoño', 'Done list', '购物清单'}, 'words:3': {'Groceries'}, f'created:{year - 1}': set(), 'modified:<2000-02': set(), '"has: x"': set(), 'pinned:false eggs': set(), 'a"b': set(),
            f'created:>={year}': {'Canción de otoño', 'Groceries', 'Done list', '购物清单'}, f'created:>{year}': set(), '': {'Canción de otoño', 'Groceries', 'Done list', '购物清单'},
        }.items():
            with self.subTest(query):
                self.assertEqual(set(self.titles(query=query)), expected)

    def test_periods(self):
        if NATIVE:
            compile_query = lambda query: self.store.call('_query', dict(query=query))
        else:
            from search import compile_query
        self.assertEqual(compile_query('created:2024-02')[1], [ms(datetime(2024, 2, 1)), ms(datetime(2024, 3, 1))])
        self.assertEqual(compile_query('created:2024')[1], [ms(datetime(2024, 1, 1)), ms(datetime(2025, 1, 1))])
        self.assertEqual(compile_query('modified:<=2024-12-31')[1], [ms(datetime(2025, 1, 1))])

    def test_wrong(self):
        for query in 'created:soon', 'has:nothing', 'words:many', '(a', 'a OR', 'NOT', ')', 'AND', 'x ' * 300, '(' * 100 + 'a':
            with self.subTest(query):
                if query == '(a':
                    self.store.call('_query', dict(query=query)) if NATIVE else compile_query(query)  # still being typed
                else:
                    self.assertRaises(NotesError, self.store.call, 'list', {'view': 'search', 'query': query})

    def test_values_never_reach_the_sql(self):
        for text in "'; DROP TABLE notes; --", 'folder:"a\' OR 1=1"', "tag:'", 'title:%':
            self.assertEqual(self.titles(query=text), [])
        self.assertEqual(len(self.titles('all')), 4)


class Notes(Base):
    def test_views_and_order(self):
        ids = [self.note(f'Note {number:03}') for number in range(120)]
        self.store.do_pin(ids[0], True)
        first = self.store.do_list('all', limit=50)
        self.assertEqual((first['items'][0]['identifier'], first['nextCursor'], first['total']), (ids[0], 50, 120))
        rest = self.store.do_list('all', limit=100, cursor=50)
        self.assertEqual((len(rest['items']), rest['nextCursor']), (70, None))
        self.assertEqual(self.titles('all', sort='title', limit=2), ['Note 000', 'Note 001'])
        self.store.db.execute('UPDATE notes SET modified = ?, created = ? WHERE uuid = ?', [*[ms(datetime.now() - timedelta(days=8))] * 2, ids[5]])
        counts = self.store.do_bootstrap()['counts']
        self.assertEqual((counts['all'], counts['today'], counts['week'], counts['pinned']), (120, 119, 119, 1))
        day = (datetime.now() - timedelta(days=8)).strftime('%Y-%m-%d')
        self.assertEqual(self.titles('day', day=day, field='created'), ['Note 005'])
        activity = self.store.do_bootstrap()['activity']
        self.assertEqual((sum(activity['created']), activity['created'][-1], activity['created'][-9]), (120, 119, 1))
        self.assertEqual(datetime.strptime(activity['start'], '%Y-%m-%d').weekday(), 0)

    def test_save_links_tags(self):
        a = self.note('Target')
        b = self.store.do_create()['identifier']
        saved = self.store.do_save(b, [line('title', ' My  title '), line('body', 'See #one, #one #2026 https://a.b/x).'), {'style': 'body', 'runs': [{'text': 'Target', 'link': f'note:{a}'}]},
                                       line('heading', 'Part'), line('monospaced', '#not a tag')])
        self.assertEqual((saved['title'], saved['tags'], saved['outline'][1]), ('My title', ['one'], {'level': 2, 'text': 'Part', 'blockIndex': 3}))
        self.assertEqual([link['url'] for link in saved['links']], ['https://a.b/x', f'note:{a}'])
        self.assertEqual([item['title'] for item in self.store.do_detail(a)['backlinks']], ['My title'])
        self.assertEqual(self.store.do_tag(b, 'two', True)['tags'], ['one', 'two'])
        self.assertEqual(self.store.do_tag(b, 'three', True)['blocks'][-1]['runs'], [{'text': '#two'}, {'text': ' #three'}])
        self.assertEqual(self.store.do_tag(b, 'One', False)['tags'], ['three', 'two'])

    def test_deleted_and_blank(self):
        a, b = self.note('Keep'), self.note('')
        self.assertIsNone(self.store.do_discard(a))
        self.assertTrue(self.store.do_discard(b))
        self.store.do_erase([a])
        self.assertEqual(self.titles('all'), ['Keep'], 'only deleted notes can be erased')
        self.store.do_trash([a])
        self.assertEqual((self.titles('all'), self.titles('deleted'), self.titles(query='keep')), ([], ['Keep'], []))
        self.store.do_restore([a])
        self.assertEqual(self.titles('all'), ['Keep'])
        self.store.do_trash([a])
        self.store.clean()
        self.assertEqual(self.titles('deleted'), ['Keep'])
        self.store.db.execute('UPDATE notes SET deleted = deleted - ?', [module.KEEP_DELETED + 1000])
        self.store.clean()
        self.assertEqual(self.titles('deleted'), [])

    def test_folders(self):
        outer = self.store.do_folder_create('Outer')
        inner = self.store.do_folder_create('Inner', outer)
        smart = self.store.do_folder_create('Milk', query='milk')
        note = self.note('Milk', folder=inner)
        folders = {item['name']: item for item in self.store.do_bootstrap()['folders']}
        self.assertEqual((folders['Inner']['path'], folders['Inner']['noteCount'], folders['Milk']['noteCount']), ('Outer/Inner', 1, 1))
        self.assertEqual(self.titles('folder', folderId=smart), ['Milk'])
        self.assertRaises(NotesError, self.store.do_folder_move, outer, inner)
        self.assertRaises(NotesError, self.store.do_folder_delete, 1)
        self.assertRaises(NotesError, self.store.do_move, [note], smart)
        self.store.do_folder_delete(outer)
        self.assertEqual((self.titles('deleted'), len(self.store.do_bootstrap()['folders'])), (['Milk'], 2))

    def test_attachments(self):
        file = self.store.do_attach('a b.png', data='iVBORw0KGgo=')
        note = self.note('Picture', {'style': 'image', 'file': file['id'], 'name': file['name']})
        detail = self.store.do_detail(note)
        self.assertEqual((detail['thumb'], detail['attachments'][0]['size'], self.titles(query='has:image')), (file['id'], 8, ['Picture']))
        self.assertEqual(self.store.do_save_attachment(file['id']), 'a b.png')
        self.assertEqual(self.store.do_save_attachment(file['id']), 'a b 2.png')
        self.store.db.execute('UPDATE files SET created = 0')
        self.store.clean()
        self.store.file(file['id'])
        self.store.do_save(note, [line('title', 'Picture')])
        self.store.clean()
        self.assertRaises(NotesError, self.store.file, file['id'])
        self.assertEqual(list((self.home / 'data' / 'files').iterdir()), [])

    def test_export(self):
        blocks = [line('title', 'A/B'), line('body', 'one *two*'), {'style': 'body', 'runs': [{'text': 'bold ', 'bold': True}, {'text': 'link', 'link': 'https://a.b'}]},
                  line('numbered', 'x'), line('bulleted', 'in', indent=1), line('numbered', 'y'), line('checklist', 'done', checked=True), line('quote', 'q\nr'),
                  {'style': 'table', 'rows': [[[{'text': 'h'}], []], [[{'text': '1|2'}], []]]}, line('monospaced', 'a\n*b*'), {'style': 'divider'}]
        rendered = self.store.call('_markdown', dict(blocks=blocks)) if NATIVE else to_markdown(blocks, {})
        self.assertEqual(rendered, '''# A/B

one \\*two\\*

**bold** [link](https://a.b)

1. x
    - in
2. y
- [x] done

> q  
> r

| h |  |
| --- | --- |
| 1\\|2 |  |

```
a
*b*
```

---''')
        note = self.store.do_create(None, blocks + [line('body', '<script>alert(1)</script>'), {'style': 'body', 'runs': [{'text': 'x', 'link': 'javascript:alert(1)'}]}])['identifier']
        self.assertEqual(self.store.templates(), ['With details'])
        self.assertEqual(self.store.do_export([note], 'markdown', 'With details'), 'A_B.md')
        self.assertIn('title: A/B\nfolder: Notes', (self.home / 'Downloads/A_B.md').read_text('utf-8'))
        text = (self.home / 'Downloads' / self.store.do_export([note], 'html')).read_text('utf-8')
        self.assertIn('&lt;script&gt;', text)
        self.assertNotIn('javascript:', text)
        self.assertEqual(self.store.do_export([note, self.note('Other')], 'markdown'), 'Notes')


class Files(Base):
    def file(self, data, name='a.txt'):
        path = self.home / name
        path.write_bytes(data)
        return str(path)

    def test_draft_survives_and_saves(self):
        path = self.file('uno\r\ndós\r\n'.encode('utf-8-sig'))
        opened = self.store.do_file_open('t1', path)
        self.assertEqual((opened['text'], opened['eol'], opened['encoding'], opened['dirty']), ('uno\ndós\n', '\r\n', 'utf-8-sig', False))
        self.store.do_file_draft('t1', 'uno\nnew')
        self.store.db.close()
        self.open()
        loaded = self.store.do_file_load('t1')
        self.assertEqual((loaded['text'], loaded['dirty'], loaded['base'], loaded['conflict']), ('uno\nnew', True, 'uno\ndós\n', None))
        saved = self.store.do_file_save('t1', 'uno\nnew')
        self.assertEqual((Path(path).read_bytes(), saved['dirty']), ('uno\r\nnew'.encode('utf-8-sig'), False))

    def test_changed_outside(self):
        path = self.file(b'one')
        self.store.do_file_open('t', path)
        self.store.do_file_draft('t', 'mine')
        time.sleep(0.05)
        self.file(b'theirs')
        self.assertEqual(self.store.do_file_load('t')['conflict'], 'changed')
        self.assertEqual(self.store.do_file_save('t', 'mine'), {'conflict': 'changed'})
        self.assertEqual(Path(path).read_bytes(), b'theirs')
        self.store.do_file_save('t', 'mine', force=True)
        self.assertEqual(Path(path).read_bytes(), b'mine')
        self.store.do_file_draft('t', 'more')
        os.unlink(path)
        self.assertEqual((self.store.do_file_load('t')['conflict'], self.store.do_file_load('t')['text']), ('missing', 'more'))
        self.store.do_file_close([])
        self.assertRaises(NotesError, self.store.do_file_load, 't')

    def test_encodings(self):
        self.assertEqual(self.store.do_file_open('t', self.file('año'.encode('latin-1')))['text'], 'año')
        self.assertEqual(self.store.do_file_save('t', 'año 😀')['encoding'], 'utf-8')
        self.assertEqual(self.store.do_file_open('t', self.file('héllo'.encode('utf-16')))['text'], 'héllo')
        self.assertRaises(NotesError, self.store.do_file_open, 't', self.file(b'\x7fELF\0\0'))
        self.assertRaises(NotesError, self.store.do_file_open, 't', str(self.home / 'nothing'))


@unittest.skipUnless(NATIVE, 'native document recovery')
class Recovery(Base):
    file = Files.file

    def test_title_only_open(self):
        path = self.file(b'content')
        self.assertEqual(self.store.do_file_open('a', path, metadataOnly=True), {'name': 'a.txt', 'path': path})
        self.assertEqual(self.store.do_file_load('a')['text'], 'content')

    def test_deleted_needs_confirmation(self):
        path = Path(self.file(b'original', "テスト # ? % ' 🐱.txt"))
        self.store.do_file_open('a', str(path))
        self.store.do_file_draft('a', 'mine')
        path.unlink()
        self.assertEqual(self.store.do_file_save('a', 'mine'), {'conflict': 'missing'})
        self.assertFalse(path.exists())
        self.assertEqual(self.store.do_file_load('a')['text'], 'mine')
        self.store.do_file_save('a', 'mine', force=True)
        self.assertEqual(path.read_text(), 'mine')

    def test_save_as_same_file_checks_changes(self):
        path = Path(self.file(b'original'))
        self.store.do_file_open('a', str(path))
        path.write_bytes(b'other')
        os.utime(path, (10, 10))
        alias = path.with_name('alias')
        alias.symlink_to(path)
        self.assertEqual(self.store.do_file_save('a', 'mine', path=str(alias)), {'conflict': 'changed'})
        self.assertEqual(path.read_bytes(), b'other')

    def test_failed_reload_keeps_draft(self):
        path = Path(self.file(b'original'))
        self.store.do_file_open('a', str(path))
        self.store.do_file_draft('a', 'mine')
        path.unlink()
        with self.assertRaises(NotesError):
            self.store.call('file_reload', {'tab': 'a'})
        self.assertEqual(self.store.do_file_load('a')['text'], 'mine')
        path.write_bytes(b'other')
        loaded = self.store.call('file_reload', {'tab': 'a'})
        self.assertEqual((loaded['text'], loaded['dirty']), ('other', False))

    def test_failed_attachment_leaves_no_file(self):
        with self.assertRaises(NotesError):
            self.store.do_attach('gone.txt', path=str(self.home / 'gone'))
        self.assertEqual(list((self.home / 'data/files').iterdir()), [])

    def test_file_size_limit_preserves_original(self):
        # An overlong temporary pathname must not fall back to truncating the original.
        import resource
        directory = self.home
        while len(os.fsencode(directory)) < 4060:
            directory /= 'a' * min(200, 4060 - len(os.fsencode(directory)))
        directory.mkdir(parents=True)
        path = directory / 'a'
        path.write_bytes(b'original')
        self.store.do_file_open('a', str(path))
        resource.prlimit(self.store.process.pid, resource.RLIMIT_FSIZE, (65536, 65536))
        with self.assertRaises(NotesError):
            self.store.do_file_save('a', 'x' * 70000)
        self.assertTrue(path.read_bytes() == b'original')


class Kill(Base):
    def test_killed_without_warning(self):
        """What call() confirmed is there after the process dies in the middle of the next write."""
        script = '''
import sys; sys.path.insert(0, sys.argv[1])
from store import Store
s = Store(sys.argv[2]); note = s.do_create()['identifier']; print(note, flush=True)
for n in range(10**9):
    s.do_save(note, [{'style': 'title', 'runs': [{'text': f'{n}'}]}, {'style': 'body', 'runs': [{'text': 'x' * 50000}]}]); s.do_session({'n': n}); print(n, flush=True)
'''
        cmd = [sys.executable, '-c', script, str(Path(module.__file__).parent), str(self.home / 'killed')]
        if NATIVE:
            cmd = [NATIVE, '--test-kill', self.home / 'killed', self.home / 'Downloads']
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
        note = process.stdout.readline().strip()
        for _ in range(20):
            process.stdout.readline()
        process.kill()
        last = [int(text) for text in process.communicate()[0].split()][-1:]
        store = Store(self.home / 'killed')
        self.addCleanup(store.db.close)
        self.assertGreaterEqual(int(store.do_detail(note)['title']), (last or [19])[0])
        self.assertEqual(store.db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')


class Speed(Base):
    def test_thousands(self):
        text = 'Lorem ipsum dolor sit amet #tag consectetur adipiscing elit sed do eiusmod tempor. ' * 25
        with self.store:
            for number in range(5000):
                identifier = str(number)
                self.store.db.execute("INSERT INTO notes (uuid, folder, blocks, title, ftitle, folded, preview, files, words, chars, items, done, created, modified) VALUES (?, 1, '', '', '', '', '', 0, 0, 0, 0, 0, ?, ?)", [identifier, number, number])
                self.store.write(identifier, [line('title', f'Note {number}'), line('body', text)])
        for name, limit, call in (('list', .3, lambda: self.store.do_list('all')), ('search', .6, lambda: self.store.do_list('search', query='"note 4321" OR nothing')),
                                  ('bootstrap', .6, self.store.do_bootstrap), ('mentions', .3, lambda: self.store.do_mentions('note 49'))):
            start = time.perf_counter()
            call()
            spent = time.perf_counter() - start
            print(f'{name} in 5000 notes: {spent * 1000:.0f} ms', file=sys.stderr)
            self.assertLess(spent, limit)
        big = [line('title', 'Big'), *[line('body', 'word ' * 20) for _ in range(20000)]]
        identifier = self.note('Big')
        start = time.perf_counter()
        self.store.do_save(identifier, big)
        print(f'save 2 MB: {(time.perf_counter() - start) * 1000:.0f} ms', file=sys.stderr)


if __name__ == '__main__':
    unittest.main()
