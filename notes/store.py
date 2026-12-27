"""Everything Notes keeps, in one SQLite file. Each change is on the disk before the page hears "done"."""
import base64
import html
import json
import mimetypes
import os
import re
import shutil
import sqlite3
import tempfile
import time
import uuid as uuids
from datetime import date, datetime, timedelta
from pathlib import Path

from search import QueryError, compile_query, fold, ms

DAY = 86400000
KEEP_DELETED = 30 * DAY
KEEP_UNUSED = DAY  # a picture that was cut may still be on the clipboard
MAX_TEXT_FILE = 50_000_000
SCHEMA = '''
CREATE TABLE folders (id INTEGER PRIMARY KEY, parent INTEGER REFERENCES folders ON DELETE CASCADE, name TEXT NOT NULL, query TEXT);
CREATE TABLE notes (id INTEGER PRIMARY KEY, uuid TEXT UNIQUE NOT NULL, folder INTEGER NOT NULL REFERENCES folders, blocks TEXT NOT NULL,
  title TEXT NOT NULL, ftitle TEXT NOT NULL, folded TEXT NOT NULL, preview TEXT NOT NULL, thumb TEXT, files INTEGER NOT NULL,
  words INTEGER NOT NULL, chars INTEGER NOT NULL, items INTEGER NOT NULL, done INTEGER NOT NULL,
  created INTEGER NOT NULL, modified INTEGER NOT NULL, pinned INTEGER NOT NULL DEFAULT 0, deleted INTEGER);
CREATE INDEX notes_modified ON notes (deleted, modified);
CREATE INDEX notes_folder ON notes (folder);
CREATE TABLE refs (note INTEGER NOT NULL REFERENCES notes ON DELETE CASCADE, kind TEXT NOT NULL, value TEXT NOT NULL, label TEXT, PRIMARY KEY (note, kind, value)) WITHOUT ROWID;
CREATE INDEX refs_value ON refs (kind, value);
CREATE TABLE files (id TEXT PRIMARY KEY, name TEXT NOT NULL, mime TEXT NOT NULL, size INTEGER NOT NULL, created INTEGER NOT NULL);
CREATE TABLE drafts (tab TEXT PRIMARY KEY, path TEXT NOT NULL, text TEXT, encoding TEXT NOT NULL, eol TEXT NOT NULL, mtime INTEGER);
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
'''
ROW = '''SELECT n.id, n.uuid, n.title, n.folder, f.name AS folderName, n.created, n.modified, n.pinned, n.deleted, n.files, n.preview, n.thumb, n.words, n.chars, n.items, n.done,
  (SELECT json_group_array(label) FROM refs WHERE note = n.id AND kind = 'tag') AS tags FROM notes n JOIN folders f ON f.id = n.folder '''
URL = re.compile(r'https?://[^\s<>"]*[^\s<>".,;:!?\'")\]}]')
TAG = re.compile(r'(?<![\w&/#])#([\w-]*[^\W\d_][\w-]*)')
CJK = '\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff'
WORDS = re.compile(rf'[{CJK}]|[^\s{CJK}]+')  # shortcut: one word per Chinese or Japanese character, use a dictionary if the count must be exact
LINE = re.compile(r'\s+')


class NotesError(Exception):
    """A message for the person, in English; the page translates it."""


def now():
    return int(time.time() * 1000)


def text_of(block):
    if block['style'] == 'table':
        return '\n'.join(' '.join(''.join(run['text'] for run in cell) for cell in row) for row in block['rows'])
    return ''.join(run['text'] for run in block.get('runs', ()))


def runs_of(block):
    if block['style'] == 'table':
        for row in block['rows']:
            for cell in row:
                yield from cell
                yield {'text': ' '}
    else:
        yield from block.get('runs', ())


def kind_of(mime):
    kind = mime.partition('/')[0]
    return kind if kind in ('image', 'video', 'audio') else 'pdf' if mime == 'application/pdf' else 'other'


def digest(blocks):
    """What the lists, the search and the inspector need to know about a note."""
    title, body, refs, outline, links, files, items, done, thumb = '', [], {}, [], [], [], 0, 0, None
    for index, block in enumerate(blocks):
        style, text = block['style'], text_of(block)
        if style in ('image', 'file'):
            files.append(block['file'])
            text = block.get('name') or ''
            kind = 'image' if style == 'image' else kind_of(block.get('mime') or '')
            thumb = thumb or (block['file'] if kind == 'image' else None)
            for facet in 'attachment', kind:
                refs['has', facet] = None
            refs['file', block['file']] = None
        elif style == 'table':
            refs['has', 'table'] = None
        elif style == 'checklist':
            items += 1
            done += bool(block.get('checked'))
            refs['has', 'checklist'] = None
        if style in ('title', 'heading', 'subheading') and text.strip():
            outline.append({'level': ('title', 'heading', 'subheading').index(style) + 1, 'text': LINE.sub(' ', text.strip()), 'blockIndex': index})
        if style != 'monospaced':
            plain = ''
            for run in runs_of(block):
                if run.get('link'):
                    links.append({'url': run['link'], 'title': run['text']})
                plain += ' ' if run.get('link') or run.get('monospaced') else run['text']
            for url in URL.findall(plain):
                links.append({'url': url, 'title': url})
            for tag in TAG.findall(URL.sub(' ', plain)):
                refs.setdefault(('tag', fold(tag)), tag)
        if not title and style not in ('image', 'file'):
            title = LINE.sub(' ', text.strip())[:300]
            body.append(text.strip()[300:])
        elif style != 'image':
            body.append(text)
    for link in links:
        refs['has', 'link'] = None
        if link['url'].startswith('note:'):
            refs['link', link['url'][5:]] = None
    text = '\n'.join(body).strip()
    ftitle = fold(title)
    return {'title': title, 'ftitle': ftitle, 'folded': f'{ftitle}\n{fold(text)}', 'preview': LINE.sub(' ', text[:400]).strip()[:200], 'thumb': thumb, 'files': len(files),
            'words': len(WORDS.findall(title)) + len(WORDS.findall(text)), 'chars': len(title) + len(text), 'items': items, 'done': done}, refs, outline, links, files


def is_blank(blocks):
    return not any(text_of(block).strip() or block['style'] in ('image', 'file', 'table') for block in blocks)


class Store:
    def __init__(self, folder, downloads=None, first_folder='Notes', thumbnail=None):
        self.home = Path(folder)
        self.files = self.home / 'files'
        self.files.mkdir(parents=True, exist_ok=True)
        self.downloads = Path(downloads or Path.home() / 'Downloads')
        self.thumbnail = thumbnail
        self.db = sqlite3.connect(self.home / 'notes.db', check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.create_function('fold', 1, fold, deterministic=True)
        # FULL: a commit survives a power cut, not only a killed process.
        self.db.executescript('PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL; PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;')
        self.new = not self.db.execute('PRAGMA user_version').fetchone()[0]
        if self.new:
            with self:
                for statement in SCHEMA.split(';\n'):
                    self.db.execute(statement)
                self.db.execute('INSERT INTO folders VALUES (1, NULL, ?, NULL)', [first_folder])
                self.db.execute('PRAGMA user_version = 1')
        self.clean()

    def __enter__(self):
        self.db.execute('BEGIN IMMEDIATE')

    def __exit__(self, error, *_):
        self.db.execute('ROLLBACK' if error else 'COMMIT')

    def clean(self):
        old = now() - KEEP_DELETED
        with self:
            self.db.execute('DELETE FROM notes WHERE deleted < ?', [old])
            unused = [row[0] for row in self.db.execute("SELECT id FROM files WHERE created < ? AND id NOT IN (SELECT value FROM refs WHERE kind = 'file')", [now() - KEEP_UNUSED])]
            self.db.executemany('DELETE FROM files WHERE id = ?', [[name] for name in unused])
        for name in unused:
            for path in self.files.glob(name + '*'):
                path.unlink(missing_ok=True)

    def call(self, name, args):
        method = getattr(self, 'do_' + name, None)
        if not method:
            raise NotesError(f'Unknown operation {name}')
        try:
            return method(**args)
        except QueryError as error:
            raise NotesError(str(error)) from None

    # State of the application

    def get(self, key, default=None):
        row = self.db.execute('SELECT value FROM state WHERE key = ?', [key]).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key, value):
        self.db.execute('INSERT INTO state VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value', [key, json.dumps(value)])

    def do_start(self):
        return {'new': self.new, 'settings': self.get('settings', {}), 'session': self.get('session'), 'saved': self.get('saved', []),
                'templates': self.templates(), 'bootstrap': self.do_bootstrap()}

    def do_session(self, session):
        self.put('session', session)

    def do_settings(self, settings):
        self.put('settings', settings)

    def do_save_search(self, name, query):
        compile_query(query)
        self.put('saved', [*self.get('saved', []), {'id': uuids.uuid4().hex, 'name': name, 'query': query}])
        return self.get('saved')

    def do_delete_search(self, id):
        self.put('saved', [item for item in self.get('saved', []) if item['id'] != id])
        return self.get('saved')

    # Reading

    def do_bootstrap(self):
        count = lambda where, *values: self.db.execute(f'SELECT count(*) FROM notes n WHERE {where}', values).fetchone()[0]
        counts = {view: count(*self.where(view)) for view in ('all', 'pinned', 'today', 'week', 'checklists', 'attachments', 'deleted')}
        sizes = dict(self.db.execute('SELECT folder, count(*) FROM notes WHERE deleted IS NULL GROUP BY folder').fetchall())
        folders, paths = [], {}
        rows = {row['id']: row for row in self.db.execute('SELECT * FROM folders')}

        def path(key):
            if key not in paths:
                row = rows[key]
                paths[key] = f'{path(row["parent"])}/{row["name"]}' if row['parent'] else row['name']
            return paths[key]
        for key, row in rows.items():
            size = sizes.get(key, 0)
            if row['query']:
                where, values = compile_query(row['query'])
                size = count(f'n.deleted IS NULL AND {where}', *values)
            folders.append({'id': key, 'name': row['name'], 'kind': 'smart' if row['query'] else 'folder', 'query': row['query'], 'parentId': row['parent'], 'noteCount': size, 'path': path(key)})
        tags = self.db.execute("SELECT min(label), count(*) FROM refs JOIN notes n ON n.id = note WHERE kind = 'tag' AND n.deleted IS NULL GROUP BY value ORDER BY value")
        return {'folders': folders, 'tags': [{'name': name, 'count': size} for name, size in tags], 'counts': counts, 'activity': self.activity()}

    def activity(self):
        end = date.today()
        start = end - timedelta(days=364 + end.weekday())
        result = {'start': start.isoformat(), 'end': end.isoformat()}
        for field in 'created', 'modified':
            days = dict(self.db.execute(f"SELECT date({field} / 1000, 'unixepoch', 'localtime') AS day, count(*) FROM notes WHERE deleted IS NULL AND {field} >= ? GROUP BY day",
                                        [ms(datetime(start.year, start.month, start.day))]).fetchall())
            result[field] = [days.get((start + timedelta(days=n)).isoformat(), 0) for n in range((end - start).days + 1)]
        return result

    def where(self, view, folderId=None, tag=None, query=None, day=None, field='modified'):
        if view == 'deleted':
            return ('n.deleted IS NOT NULL',)
        today = datetime.combine(date.today(), datetime.min.time())
        values = []
        if view == 'folder':
            row = self.db.execute('SELECT query FROM folders WHERE id = ?', [folderId]).fetchone()
            if not row:
                raise NotesError('This folder no longer exists.')
            where, values = compile_query(row[0]) if row[0] else ('n.folder = ?', [folderId])
        elif view == 'search':
            where, values = compile_query(query)
        elif view == 'tag':
            where, values = "n.id IN (SELECT note FROM refs WHERE kind = 'tag' AND value = ?)", [fold(tag)]
        elif view == 'day':
            start = datetime.strptime(day, '%Y-%m-%d')
            column = 'created' if field == 'created' else 'modified'
            where, values = f'n.{column} >= ? AND n.{column} < ?', [ms(start), ms(start + timedelta(days=1))]
        elif view in ('today', 'week'):
            where, values = 'n.modified >= ?', [ms(today - timedelta(days=6 if view == 'week' else 0))]
        else:
            where = {'all': '1', 'recent': '1', 'pinned': 'n.pinned', 'checklists': 'n.items > 0', 'attachments': 'n.files > 0'}[view]
        return (f'n.deleted IS NULL AND ({where})', *values)

    def row(self, row):
        return {'id': row['id'], 'identifier': row['uuid'], 'title': row['title'], 'folder': row['folderName'], 'folderId': row['folder'], 'created': row['created'], 'modified': row['modified'],
                'pinned': bool(row['pinned']), 'deleted': row['deleted'], 'attachmentCount': row['files'], 'bodyPreview': row['preview'], 'thumb': row['thumb'], 'tags': json.loads(row['tags']),
                'wordCount': row['words'], 'charCount': row['chars'], 'checklist': {'done': row['done'], 'total': row['items']} if row['items'] else None}

    def do_list(self, view, sort='modified', limit=80, cursor=0, **rest):
        where, *values = self.where(view, **rest)
        order = {'modified': 'n.modified DESC', 'created': 'n.created DESC', 'title': 'n.ftitle'}[sort]
        if view == 'deleted':
            order = 'n.deleted DESC'
        elif sort != 'title' and view not in ('pinned', 'recent'):
            order = 'n.pinned DESC, ' + order
        rows = self.db.execute(f'{ROW} WHERE {where} ORDER BY {order}, n.id LIMIT ? OFFSET ?', [*values, limit + 1, cursor]).fetchall()
        total = self.db.execute(f'SELECT count(*) FROM notes n WHERE {where}', values).fetchone()[0]
        return {'items': [self.row(row) for row in rows[:limit]], 'nextCursor': cursor + limit if len(rows) > limit else None, 'total': total}

    def do_mentions(self, query):
        needle = fold(query)
        rows = self.db.execute(f'{ROW} WHERE n.deleted IS NULL AND instr(n.ftitle, ?) ORDER BY instr(n.ftitle, ?) = 1 DESC, n.modified DESC LIMIT 12', [needle, needle])
        return [self.row(row) for row in rows]

    def find(self, identifier):
        row = self.db.execute(ROW + 'WHERE n.uuid = ?', [identifier]).fetchone()
        if not row:
            raise NotesError('This note no longer exists.')
        return row

    def blocks(self, identifier):
        row = self.db.execute('SELECT blocks FROM notes WHERE uuid = ?', [identifier]).fetchone()
        if not row:
            raise NotesError('This note no longer exists.')
        return json.loads(row[0])

    def about(self, identifier, outline, links, files):
        back = self.db.execute(ROW + "WHERE n.deleted IS NULL AND n.uuid != ? AND n.id IN (SELECT note FROM refs WHERE kind = 'link' AND value = ?) ORDER BY n.modified DESC", [identifier, identifier])
        known = {row['id']: dict(row) for row in self.db.execute(f'SELECT id, name, mime, size FROM files WHERE id IN ({",".join("?" * len(files))})', files)}
        return {**self.row(self.find(identifier)), 'outline': outline, 'links': links, 'attachments': [known[key] for key in dict.fromkeys(files) if key in known],
                'backlinks': [{'identifier': row['uuid'], 'title': row['title'], 'folder': row['folderName']} for row in back]}

    def do_detail(self, identifier):
        blocks = self.blocks(identifier)
        return {**self.about(identifier, *digest(blocks)[2:]), 'blocks': blocks}

    # Writing notes

    def write(self, identifier, blocks, **columns):
        values, refs, *rest = digest(blocks)
        values |= {'blocks': json.dumps(blocks, ensure_ascii=False, separators=(',', ':')), **columns}
        self.db.execute(f'UPDATE notes SET {", ".join(f"{name} = ?" for name in values)} WHERE uuid = ?', [*values.values(), identifier])
        key = self.db.execute('SELECT id FROM notes WHERE uuid = ?', [identifier]).fetchone()[0]
        self.db.execute('DELETE FROM refs WHERE note = ?', [key])
        self.db.executemany('INSERT INTO refs VALUES (?, ?, ?, ?)', [(key, *ref, label) for ref, label in refs.items()])
        return rest

    def do_create(self, folder=None, blocks=None):
        identifier, moment = str(uuids.uuid4()), now()
        if not self.db.execute('SELECT 1 FROM folders WHERE id = ? AND query IS NULL', [folder]).fetchone():
            folder = 1
        with self:
            self.db.execute("INSERT INTO notes (uuid, folder, blocks, title, ftitle, folded, preview, files, words, chars, items, done, created, modified) VALUES (?, ?, '', '', '', '', '', 0, 0, 0, 0, 0, ?, ?)",
                            [identifier, folder, moment, moment])
            self.write(identifier, blocks or [{'style': 'title', 'runs': []}])
        return self.do_detail(identifier)

    def do_save(self, identifier, blocks):
        self.find(identifier)
        with self:
            rest = self.write(identifier, blocks, modified=now())
        return self.about(identifier, *rest)

    def do_discard(self, identifier):
        """A note nobody wrote anything in does not stay."""
        if is_blank(self.blocks(identifier)):
            self.db.execute('DELETE FROM notes WHERE uuid = ?', [identifier])
            return True

    def change(self, identifiers, sql, *values):
        with self:
            self.db.executemany(f'UPDATE notes SET {sql} WHERE uuid = ?', [[*values, identifier] for identifier in identifiers])

    def do_pin(self, identifier, pinned):
        self.change([identifier], 'pinned = ?', pinned)

    def do_move(self, identifiers, folder):
        if not self.db.execute('SELECT 1 FROM folders WHERE id = ? AND query IS NULL', [folder]).fetchone():
            raise NotesError('This folder no longer exists.')
        self.change(identifiers, 'folder = ?, deleted = NULL', folder)

    def do_trash(self, identifiers):
        self.change(identifiers, 'deleted = ?', now())

    def do_restore(self, identifiers):
        self.change(identifiers, 'deleted = NULL')

    def do_erase(self, identifiers=None):
        """Only what is already in Recently Deleted; without names, all of it."""
        with self:
            if identifiers is None:
                self.db.execute('DELETE FROM notes WHERE deleted IS NOT NULL')
            else:
                self.db.executemany('DELETE FROM notes WHERE uuid = ? AND deleted IS NOT NULL', [[name] for name in identifiers])

    def do_tag(self, identifier, tag, add):
        blocks, same = self.blocks(identifier), re.compile(rf'\s?(?<![\w&/#])#{re.escape(tag)}(?![\w-])', re.IGNORECASE)
        if add:
            last = blocks[-1]
            if last['style'] == 'body' and TAG.fullmatch(text_of(last).strip().split(' ')[0]):
                last['runs'].append({'text': f' #{tag}'})
            else:
                blocks.append({'style': 'body', 'runs': [{'text': f'#{tag}'}]})
        else:
            for block in blocks:
                for run in block.get('runs', ()) if block['style'] != 'monospaced' else ():
                    if not run.get('link') and not run.get('monospaced'):
                        run['text'] = same.sub('', run['text'])
                if 'runs' in block:
                    block['runs'] = [run for run in block['runs'] if run['text']]
        with self:
            self.write(identifier, blocks, modified=now())
        return self.do_detail(identifier)

    # Folders

    def do_folder_create(self, name, parent=None, query=None):
        if query is not None:
            compile_query(query)
            if not query.strip():
                raise NotesError('A smart folder needs a search.')
        return self.db.execute('INSERT INTO folders (parent, name, query) VALUES (?, ?, ?)', [parent, name, query]).lastrowid

    def do_folder_update(self, id, name, query=None):
        if query is not None:
            compile_query(query)
        self.db.execute('UPDATE folders SET name = ?, query = ? WHERE id = ?', [name, query, id])

    def do_folder_move(self, id, parent):
        above = parent
        while above is not None:
            if above == id:
                raise NotesError('A folder cannot go inside itself.')
            above = self.db.execute('SELECT parent FROM folders WHERE id = ?', [above]).fetchone()[0]
        self.db.execute('UPDATE folders SET parent = ? WHERE id = ?', [parent, id])

    def do_folder_delete(self, id):
        """Its notes, and those of the folders inside, go to Recently Deleted."""
        if id == 1:
            raise NotesError('The first folder always stays.')
        with self:
            self.db.execute('''WITH RECURSIVE inside (id) AS (SELECT ? UNION SELECT f.id FROM folders f JOIN inside ON f.parent = inside.id)
                UPDATE notes SET folder = 1, deleted = coalesce(deleted, ?) WHERE folder IN (SELECT id FROM inside)''', [id, now()])
            self.db.execute('DELETE FROM folders WHERE id = ?', [id])

    # Attachments

    def file(self, identifier):
        row = self.db.execute('SELECT * FROM files WHERE id = ?', [identifier]).fetchone()
        path = next((path for path in self.files.glob(identifier + '*') if not path.name.endswith('.thumb')), None) if row else None
        if not path:
            raise NotesError('This attachment is missing.')
        return row, path

    def do_attach(self, name, data=None, path=None, mime=None):
        name = os.path.basename(name) or 'file'
        mime = mime or mimetypes.guess_type(name)[0] or 'application/octet-stream'
        identifier = str(uuids.uuid4())
        target = self.files / (identifier + (re.search(r'(\.\w{1,10})?$', name).group()))
        with open(target, 'wb') as file:
            if path:
                with open(path, 'rb') as origin:
                    shutil.copyfileobj(origin, file, 1 << 20)
            else:
                file.write(base64.b64decode(data))
            file.flush()
            os.fsync(file.fileno())
        self.db.execute('INSERT INTO files VALUES (?, ?, ?, ?, ?)', [identifier, name, mime, target.stat().st_size, now()])
        return {'id': identifier, 'name': name, 'mime': mime, 'size': target.stat().st_size}

    def picture(self, identifier, small=False):
        """The type and the path of an attachment, for the page; small ones are kept next to it."""
        row, path = self.file(identifier)
        thumb = self.files / (identifier + '.thumb')
        if small and self.thumbnail and row['mime'] != 'image/svg+xml':
            if not thumb.exists() and not self.thumbnail(str(path), str(thumb)):
                return row['mime'], path
            return 'image/png', thumb
        return row['mime'], path

    def do_save_attachment(self, identifier):
        row, path = self.file(identifier)
        target = self.free(self.downloads, row['name'])
        shutil.copyfile(path, target)
        return target.name

    def do_read_text(self, path):
        """A Markdown file to turn into a note."""
        return {'name': Path(path).stem, 'text': self.read(path)[0]}

    # Text files, as in Notepad: a tab keeps what was typed until it is saved or thrown away

    def do_file_open(self, tab, path, metadataOnly=False):
        path = os.path.realpath(path)
        self.draft(tab, path, None, *self.read(path)[1:])
        if metadataOnly:
            return {'path': path, 'name': os.path.basename(path)}
        return self.do_file_load(tab)

    def do_file_reload(self, tab):
        row = self.db.execute('SELECT path FROM drafts WHERE tab = ?', [tab]).fetchone()
        if not row:
            raise NotesError('This file cannot be read.')
        return self.do_file_open(tab, row['path'])

    def read(self, path):
        try:
            if os.path.getsize(path) > MAX_TEXT_FILE:
                raise NotesError('This file is too big to edit here.')
            data, mtime = Path(path).read_bytes(), os.stat(path).st_mtime_ns
        except OSError as error:
            raise NotesError('This file cannot be read.') from error
        encoding = next((name for mark, name in ((b'\xef\xbb\xbf', 'utf-8-sig'), (b'\xff\xfe', 'utf-16'), (b'\xfe\xff', 'utf-16')) if data.startswith(mark)), 'utf-8')
        if encoding == 'utf-8' and b'\0' in data[:8192]:
            raise NotesError('This is not a text file.')
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            encoding = 'latin-1'
            text = data.decode(encoding)
        eol = '\r\n' if text.count('\r\n') * 2 > text.count('\n') else '\n'
        return text.replace('\r\n', '\n').replace('\r', '\n'), encoding, eol, mtime

    def draft(self, tab, path, text, encoding, eol, mtime):
        self.db.execute('INSERT OR REPLACE INTO drafts VALUES (?, ?, ?, ?, ?, ?)', [tab, path, text, encoding, eol, mtime])

    def do_file_load(self, tab):
        row = self.db.execute('SELECT * FROM drafts WHERE tab = ?', [tab]).fetchone()
        if not row:
            raise NotesError('This file cannot be read.')
        result = {'path': row['path'], 'name': os.path.basename(row['path']), 'encoding': row['encoding'], 'eol': row['eol'], 'text': row['text'], 'dirty': row['text'] is not None, 'conflict': None}
        try:
            text, encoding, eol, mtime = self.read(row['path'])
        except NotesError:
            if row['text'] is None:
                raise
            return result | {'conflict': 'missing', 'base': None}
        if row['text'] is None:
            self.draft(tab, row['path'], None, encoding, eol, mtime)
            return result | {'text': text, 'base': text, 'encoding': encoding, 'eol': eol}
        return result | {'base': text, 'conflict': 'changed' if mtime != row['mtime'] else None}

    def do_file_draft(self, tab, text):
        self.db.execute('UPDATE drafts SET text = ? WHERE tab = ?', [text, tab])

    def do_file_save(self, tab, text, path=None, force=False):
        row = self.db.execute('SELECT * FROM drafts WHERE tab = ?', [tab]).fetchone()
        target = os.path.realpath(path or row['path'])
        exists = os.path.exists(target)
        if not force and not path and exists and os.stat(target).st_mtime_ns != row['mtime']:
            return {'conflict': 'changed'}
        encoding = row['encoding']
        data = text.replace('\n', row['eol'])
        try:
            data = data.encode(encoding)
        except UnicodeEncodeError:  # an emoji in an old file
            encoding = 'utf-8'
            data = data.encode(encoding)
        try:
            try:
                handle, temporary = tempfile.mkstemp(dir=os.path.dirname(target), prefix='.notes-')
            except OSError:  # the file may be written to, its folder not
                with open(target, 'wb') as file:
                    file.write(data)
                    file.flush()
                    os.fsync(file.fileno())
            else:
                try:
                    with open(handle, 'wb') as file:
                        file.write(data)
                        file.flush()
                        os.fsync(file.fileno())
                    if exists:
                        shutil.copymode(target, temporary)
                    else:
                        mask = os.umask(0)
                        os.umask(mask)
                        os.chmod(temporary, 0o666 & ~mask)
                    os.replace(temporary, target)
                except BaseException:
                    os.unlink(temporary)
                    raise
            mtime = os.stat(target).st_mtime_ns
        except OSError as error:
            raise NotesError('This file cannot be written.') from error
        self.draft(tab, target, None, encoding, row['eol'], mtime)
        return self.do_file_load(tab)

    def do_file_close(self, keep):
        """Forgets the files of every tab that is no longer there."""
        self.db.execute(f'DELETE FROM drafts WHERE tab NOT IN ({",".join("?" * len(keep))})', keep)

    # Export

    def free(self, folder, name):
        folder.mkdir(parents=True, exist_ok=True)
        name = re.sub(r'[\x00-\x1f/\\:*?"<>|\u202a-\u202e\u2066-\u2069]', '_', name).strip(' .')[:120] or 'Note'
        stem, suffix = os.path.splitext(name)
        target, number = folder / name, 2
        while target.exists():
            target, number = folder / f'{stem} {number}{suffix}', number + 1
        return target

    def templates(self):
        folder = self.home / 'templates'
        if not folder.exists():
            folder.mkdir()
            (folder / 'With details.md').write_text('---\ntitle: {{title}}\nfolder: {{folder}}\ntags: {{tags}}\ncreated: {{created}}\nmodified: {{modified}}\n---\n\n{{body}}\n', encoding='utf-8')
        return sorted(path.stem for path in folder.glob('*.md'))

    def do_markdown(self, identifiers):
        return '\n\n'.join(to_markdown(self.blocks(identifier), {}) for identifier in identifiers)

    def do_export(self, identifiers, format, template=None):
        folder = self.downloads
        if len(identifiers) > 1:
            folder = self.free(folder, 'Notes')
            folder.mkdir()
        layout = (self.home / 'templates' / f'{os.path.basename(template)}.md').read_text(encoding='utf-8') if template else '{{body}}\n'
        for identifier in identifiers:
            row, blocks = self.find(identifier), self.blocks(identifier)
            target = self.free(folder, (row['title'] or 'Note') + ('.html' if format == 'html' else '.md'))
            names = {}
            for block in blocks:
                if block['style'] in ('image', 'file') and block['file'] not in names:
                    try:
                        info, path = self.file(block['file'])
                    except NotesError:
                        continue
                    beside = self.free(folder / f'{target.stem} files', info['name'])
                    shutil.copyfile(path, beside)
                    names[block['file']] = f'{beside.parent.name}/{beside.name}'
            day = lambda moment: datetime.fromtimestamp(moment / 1000).strftime('%Y-%m-%d %H:%M')
            if format == 'html':
                text = to_html(row['title'], blocks, names)
            else:
                values = {'title': row['title'], 'folder': row['folderName'], 'tags': ', '.join(json.loads(row['tags'])), 'created': day(row['created']), 'modified': day(row['modified']), 'body': to_markdown(blocks, names)}
                text = re.sub(r'\{\{(\w+)\}\}', lambda match: values.get(match[1], match[0]), layout)
            target.write_text(text, encoding='utf-8')
        return (folder if len(identifiers) > 1 else target).name


# Export formats

def quote_path(path):
    return path.replace('%', '%25').replace(' ', '%20').replace('(', '%28').replace(')', '%29')


def run_markdown(run):
    text = run['text']
    if run.get('monospaced'):
        text = f'`{text}`'
    else:
        text = re.sub(r'([\\`*_\[\]<>])', r'\\\1', text)
    lead, core, trail = re.match(r'(\s*)(.*?)(\s*)$', text, re.S).groups()
    if not core:
        return text
    for name, before, after in ('bold', '**', '**'), ('italic', '*', '*'), ('strikethrough', '~~', '~~'), ('underlined', '<u>', '</u>'), ('highlight', '==', '=='):
        if run.get(name):
            core = before + core + after
    if run.get('link'):
        core = f'[{core}]({quote_path(run["link"])})'
    return lead + core + trail


def to_markdown(blocks, names):
    lines, numbers, before = [], {}, None
    for block in blocks:
        style, indent = block['style'], block.get('indent', 0)
        text = ''.join(map(run_markdown, block.get('runs', ()))).replace('\n', '  \n')
        in_list = style in ('bulleted', 'dashed', 'numbered', 'checklist')
        if style == 'numbered':
            numbers = {level: number for level, number in numbers.items() if level <= indent}
            numbers[indent] = numbers[indent] + 1 if indent in numbers else block.get('start') or 1
        elif not in_list:
            numbers = {}
        if style == 'table':
            rows = [[''.join(map(run_markdown, cell)).replace('|', '\\|').replace('\n', ' ') for cell in row] for row in block['rows']]
            text = '\n'.join(f'| {" | ".join(row)} |' for row in (rows[0], ['---'] * len(rows[0]), *rows[1:]))
        elif style == 'monospaced':
            text = ''.join(run['text'] for run in block.get('runs', ()))
            text = f'```\n{text}\n```'
        elif style in ('image', 'file'):
            text = f'{"!" if style == "image" else ""}[{block.get("name") or ""}]({quote_path(names.get(block["file"], ""))})'
        else:
            text = {'title': '# ', 'heading': '## ', 'subheading': '### ', 'quote': '> ', 'bulleted': '- ', 'dashed': '- ', 'numbered': f'{numbers.get(indent)}. ',
                    'checklist': f'- [{"x" if block.get("checked") else " "}] ', 'divider': '---'}.get(style, '') + text
            if style == 'quote':
                text = text.replace('\n', '\n> ')
        if in_list:
            text = '    ' * indent + text
        elif not text.strip():
            continue
        if lines and not (in_list and before) and not (style == before == 'quote'):
            lines.append('')
        lines.append(text)
        before = in_list or style
        before = before if in_list or style == 'quote' else None
    return '\n'.join(lines)


def run_html(run):
    text = html.escape(run['text']).replace('\n', '<br>')
    for name, tag in ('monospaced', 'code'), ('bold', 'strong'), ('italic', 'em'), ('underlined', 'u'), ('strikethrough', 's'), ('highlight', 'mark'):
        if run.get(name):
            text = f'<{tag}>{text}</{tag}>'
    return f'<a href="{html.escape(run["link"])}">{text}</a>' if re.match(r'(https?|mailto|tel):', run.get('link') or '') else text


def to_html(title, blocks, names):
    body = []
    for block in blocks:
        style, text = block['style'], ''.join(map(run_html, block.get('runs', ())))
        indent = f' style="margin-left:{block["indent"] * 1.6}em"' if block.get('indent') else ''
        if style == 'table':
            text = ''.join('<tr>' + ''.join(f'<{tag}>{"".join(map(run_html, cell))}</{tag}>' for cell in row) + '</tr>' for tag, row in zip(['th'] + ['td'] * len(block['rows']), block['rows']))
            body.append(f'<table>{text}</table>')
        elif style in ('image', 'file'):
            name, link = html.escape(block.get('name') or ''), html.escape(quote_path(names.get(block['file'], '')))
            body.append(f'<p><img src="{link}" alt="{name}"></p>' if style == 'image' else f'<p><a href="{link}">{name}</a></p>')
        elif style == 'divider':
            body.append('<hr>')
        elif style in ('bulleted', 'dashed', 'numbered', 'checklist'):
            tag, attributes = 'ol' if style == 'numbered' else 'ul', indent
            if style == 'numbered':
                attributes += f' start="{block.get("start") or 1}"'
            box = f'<input type="checkbox" disabled{" checked" if block.get("checked") else ""}> ' if style == 'checklist' else ''
            if body and body[-1][0] == f'<{tag}{indent}':  # the same list goes on
                body[-1][1].append(f'<li>{box}{text}</li>')
            else:
                body.append((f'<{tag}{indent}', [f'<li>{box}{text}</li>'], f'<{tag}{attributes}>', f'</{tag}>'))
        else:
            tag = {'title': 'h1', 'heading': 'h2', 'subheading': 'h3', 'quote': 'blockquote', 'monospaced': 'pre'}.get(style, 'p')
            body.append(f'<{tag}{indent}>{text or "<br>"}</{tag}>')
    text = '\n'.join(part if isinstance(part, str) else part[2] + ''.join(part[1]) + part[3] for part in body)
    return f'''<!doctype html>
<meta charset="utf-8"><title>{html.escape(title)}</title>
<style>body{{font:16px/1.55 "SF Pro Text",system-ui,sans-serif;max-width:44em;margin:3em auto;padding:0 1em}}img{{max-width:100%;border-radius:10px}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:.4em .7em;text-align:left}}blockquote{{margin:0;padding-left:1em;border-left:3px solid #ccc;color:#666}}pre{{background:#f3f3f4;padding:.6em 1em}}</style>
{text}
'''
