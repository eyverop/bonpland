"""Notes in a real GNOME Shell. "outside" uses it only with the keyboard and the pointer, and looks at what it keeps; "inside" also asks the page."""
import http.server, json, os, shutil, signal, sqlite3, subprocess, sys, threading, time
from pathlib import Path
import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, Gio, GLib

APP = os.environ.get('NOTES_BENCH_APP', '/usr/local/share/bonpland-notes/bonpland-notes')
DATA = Path.home() / '.local/share/bonpland-notes'
WINDOW = "global.get_window_actors().find(a => /eyver.bonpland.Notes/i.test((a.meta_window.get_wm_class() ?? '') + a.meta_window.get_gtk_application_id()))"
os.environ['WAYLAND_DISPLAY'] = 'wayland-0'
os.environ.pop('DISPLAY', None)
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
failed = []


def call(path, method, args):
    interface, _, member = method.rpartition('.')
    return bus.call_sync('org.gnome.Shell', path, interface, member, args, None, Gio.DBusCallFlags.NONE, 20000, None).unpack()


def ev(code):
    ok, value = call('/org/gnome/Shell', 'org.gnome.Shell.Eval', GLib.Variant('(s)', (code,)))
    if not ok: raise RuntimeError(f'{value}: {code[:200]}')
    return json.loads(value) if value else None


def check(what, good, detail=''):
    print('ok  ' if good else 'FAIL', what, detail, flush=True)
    if not good: failed.append(what)


def until(what, test, seconds=20):
    end, value = time.time() + seconds, None
    while time.time() < end:
        try:
            value = test()
            if value: return check(what, True) or value
        except (GLib.Error, RuntimeError, sqlite3.Error, TypeError, KeyError, IndexError) as error: value = error
        time.sleep(0.02)
    check(what, False, repr(value)); shot('failed-' + what.replace(' ', '-')[:40])


def shot(name):
    time.sleep(0.4)
    call('/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot.Screenshot', GLib.Variant('(bbs)', (False, False, f'/out/notes-{name}.png')))


CONTROL, SHIFT, ALT = 0xffe3, 0xffe1, 0xffe9
ENTER, ESCAPE, HOME, END = 0xff0d, 0xff1b, 0xff50, 0xff57
now = 'imports.gi.GLib.get_monotonic_time()'
def key(*values):
    ev('; '.join(f'global.KB.notify_keyval({now}, {value if isinstance(value, int) else ord(value)}, {down})' for down, order in ((1, values), (0, values[::-1])) for value in order)); time.sleep(0.03)
def write(text):
    for letter in text: key(ENTER if letter == '\n' else letter)
def click(x, y):
    ev(f'global.P.notify_absolute_motion({now}, {x}, {y})'); time.sleep(0.05)
    for down in 1, 0: ev(f'global.P.notify_button({now}, 1, {down})'); time.sleep(0.03)


def read(sql, *values):
    with sqlite3.connect(f'file:{DATA}/notes.db?mode=ro', uri=True) as db: return db.execute(sql, values).fetchall()
def session():
    kept = json.loads(read("SELECT value FROM state WHERE key = 'session'")[0][0])
    return [(tab['id'], tab.get('title'), tab.get('file', {}).get('path')) for tab in kept['tabs']], kept['active']
def note(title): return json.loads(read('SELECT blocks FROM notes WHERE title = ? AND deleted IS NULL', title)[0][0])
def text(blocks): return '\n'.join(''.join(run['text'] for run in block.get('runs', ())) for block in blocks)
def windows(): return ev(f'!!{WINDOW}')
def running(): return subprocess.run(['pgrep', '-f', '^' + APP + r'( |$)'], capture_output=True, text=True).stdout.split()


def start(*args, new=True):
    begin = time.monotonic()
    process = subprocess.Popen([APP, *args], stdout=open('/out/notes.log', 'a'), stderr=subprocess.STDOUT)
    if new:
        until('the window opens', windows); seen = time.monotonic() - begin
        until('the page is drawn', lambda: ev(f"{WINDOW}.meta_window.has_focus()") and painted())
        drawn = time.monotonic() - begin
        print(f'     window in {seen:.2f} s, page in {drawn:.2f} s', flush=True)
        time.sleep(0.6)
        return process, seen, drawn


def painted():  # the gold folders of the sidebar or the mark of a tab, not the yellow window button
    call('/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot.ScreenshotWindow', GLib.Variant('(bbbs)', (False, False, False, '/tmp/window.png')))
    small = GdkPixbuf.Pixbuf.new_from_file('/tmp/window.png'); data, step, width = small.get_pixels(), small.get_n_channels(), small.get_width()
    row = small.get_rowstride()
    return sum(1 for y in range(0, 200, 2) for at in range(y * row + (0 if y > 44 else 130 * step), y * row + width * step, 2 * step) if data[at] > 220 and 140 < data[at + 1] < 215 and data[at + 2] < 110) > 8


def close_button():
    left, top, *_ = ev(f'(() => {{ const r = {WINDOW}.meta_window.get_frame_rect(); return [r.x, r.y]; }})()')
    call('/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot.Screenshot', GLib.Variant('(bbs)', (False, False, '/tmp/screen.png')))
    screen = GdkPixbuf.Pixbuf.new_from_file('/tmp/screen.png'); data, step, row = screen.get_pixels(), screen.get_n_channels(), screen.get_rowstride()
    red = [(x, y) for y in range(top, top + 40) for x in range(left, left + 60) if (lambda r, g, b: r > 200 and g < 130 and b < 130)(*data[y * row + x * step:y * row + x * step + 3])]
    print('     the close button is', f'red, {len(red)} pixels' if red else 'the one of GTK')
    return (sum(x for x, _ in red) // len(red), sum(y for _, y in red) // len(red)) if red else (left + 22, top + 26)


def benchmark():
    from bench import measure
    program = Path(APP).parent
    size = sum(p.stat().st_size for p in program.rglob('*') if p.is_file() and p.name not in ('LICENSE', 'THIRD_PARTY_LICENSES.txt', 'index.html'))
    shutil.rmtree(DATA, ignore_errors=True)
    subprocess.run(['sudo', 'sh', '-c', 'sync; echo 3 > /proc/sys/vm/drop_caches'], check=True)
    for i in range(4):
        process, seen, drawn = start()
        time.sleep(1)
        measure(process.pid, program=APP, run=i, window_ms=round(seen*1000), page_ms=round(drawn*1000), bytes=size)
        key(ALT, 0xffc1)
        process.wait(timeout=10)
        until('benchmark window closed', lambda: not windows())


    if 'NOTES_BENCH_APP' not in os.environ:
        os.environ['NOTES_PROFILE'] = '1'
        for i in range(4):
            for variant in (range(4) if i % 2 == 0 else reversed(range(4))):
                for bit, k, v in [(1, 'GSK_RENDERER', 'cairo'), (2, 'WEBKIT_DISABLE_DMABUF_RENDERER', '1')]:
                    if variant & bit: os.environ[k] = v
                    else: os.environ.pop(k, None)
                offset = Path('/out/notes.log').stat().st_size
                t = GLib.get_monotonic_time()
                p, seen, drawn = start()
                time.sleep(.55)
                probe = 'import bench,sys; pid=int(sys.argv[1]); r=bench.sample(pid); print(r[pid][1],sum(v[1] for v in r.values()))'
                pss = subprocess.check_output(['sudo', 'python3', '-c', probe, str(p.pid)], cwd=Path(__file__).parent).decode().strip()
                print('profile', variant, i, round(seen*1000), round(drawn*1000), pss,
                      [(line.split()[2], round((int(line.split()[1])-t)/1000)) for line in Path('/out/notes.log').read_bytes()[offset:].decode(errors='replace').splitlines() if line.startswith('profile ')], flush=True)
                if i == 1:
                    shot('profile-' + str(variant))
                key(ALT, 0xffc1)
                p.wait(timeout=10)
                until('profile window closed', lambda: not windows())


def outside():
    cases = Path(__file__).resolve().parents[1] / 'notes/tests'
    check('native recovery', subprocess.run([sys.executable, '-m', 'unittest', '-v', 'test_store.Recovery'],
          cwd=cases, env={**os.environ, 'BONPLAND_TEST_NOTES': APP + '-test'}).returncode == 0)
    shutil.rmtree(DATA, ignore_errors=True)
    subprocess.run(['sudo', 'sh', '-c', 'sync; echo 3 > /proc/sys/vm/drop_caches'])
    print('     nothing in memory:'); start()
    until('the first note says hello', lambda: read('SELECT title FROM notes')[0][0] == 'Welcome to Notes')  # the page writes it, a moment after it is drawn
    check('nobody else can read the notes', DATA.stat().st_mode & 0o77 == 0, oct(DATA.stat().st_mode))
    shot('welcome')
    key(CONTROL, 't'); time.sleep(0.4)
    write('Shopping list\nFor Sunday\n[] Apples\nPears'); time.sleep(0.6)
    until('what was typed is kept', lambda: [b['style'] for b in note('Shopping list')] == ['title', 'body', 'checklist', 'checklist'])
    file = Path('/tmp/todo.txt'); file.write_bytes(b'first\r\nsecond\r\n')
    start(str(file), new=False)
    until('a file opens in the same window', lambda: str(file) in [tab[2] for tab in session()[0]] and len(running()) == 1)
    time.sleep(0.4); key(CONTROL, HOME); write('zero '); time.sleep(0.6)
    until('its text is kept without saving', lambda: read('SELECT text FROM drafts')[0][0] == 'zero first\nsecond\n')
    before = session(); shot('file')
    for pid in running(): os.kill(int(pid), signal.SIGKILL)
    until('killed', lambda: not windows())
    print('     again:'); start()
    until('the same tabs come back', lambda: session() == before)
    write('and '); until('with the cursor where it was', lambda: read('SELECT text FROM drafts')[0][0] == 'zero and first\nsecond\n')
    check('the file has not changed', file.read_bytes() == b'first\r\nsecond\r\n')
    key(CONTROL, SHIFT, 0xff09); time.sleep(0.4); write(' and grapes'); shot('tab-before')
    begin = time.time(); key(ALT, 0xffc1)
    until('it closes without asking', lambda: not windows() and not running()); print(f'     closed in {time.time() - begin:.2f} s')
    check('with the last words', text(note('Shopping list')).endswith('Pears and grapes'), text(note('Shopping list')))
    start(); key(CONTROL, 0xff09); time.sleep(0.4); key(CONTROL, 's')
    until('the file is saved when asked', lambda: file.read_bytes() == b'zero and first\r\nsecond\r\n')
    copy = Path('/tmp/copy.txt'); copy.unlink(missing_ok=True)
    main = ev(f'{WINDOW}.meta_window.get_id()'); focused = 'global.display.focus_window?.get_id()'
    def chooser(): until('the file chooser opens', lambda: ev(focused) not in (None, main)); time.sleep(1)
    key(CONTROL, SHIFT, 's'); chooser(); shot('save-as'); key(CONTROL, 'a'); write(str(copy)); time.sleep(0.5); key(ENTER)
    until('and with another name', lambda: copy.read_bytes() == file.read_bytes() if copy.exists() else None)
    until('and it closes', lambda: ev(focused) == main)
    file.write_text('other\n'); key(CONTROL, 'o'); chooser(); shot('open'); write(str(file)); time.sleep(0.8); key(ENTER)
    until('a file is chosen', lambda: str(file) in [tab[2] for tab in session()[0]])
    time.sleep(0.5); shot('before-closing')
    if ev("Main.extensionManager.lookup('global-menu@unmade.space')?.state === 1"):
        titles = "Object.values(Main.panel.statusArea).filter(b => b._globalMenuButton && !b._globalMenuAppName && b.mapped)"
        until('its menus are in the top bar', lambda: ev(f'{titles}.map(b => b._titleLabel.text)') == ['File', 'Edit', 'Format', 'View'])
        count = len(session()[0]); ev(f'(() => {{ {titles}[0].menu.open(false); return 1; }})()'); shot('menu')
        ev(f"(() => {{ const walk = m => m._getMenuItems().flatMap(i => [i, ...(i.menu ? walk(i.menu) : [])]); walk({titles}[0].itemsMenu).find(i => i.label?.text === 'New Tab').activate(null); return 1; }})()")
        until('and they work', lambda: len(session()[0]) == count + 1)
    click(*close_button())
    until('the close button closes', lambda: not windows() and not running())
    start('--new'); until('a new note from the dock', lambda: len(session()[0]) >= 4 and session()[0][-1][2] is None)
    for pid in running(): os.kill(int(pid), signal.SIGTERM)
    until('the end of the session closes it well', lambda: not running())

    start()
    with sqlite3.connect(DATA / 'notes.db') as lock:
        lock.execute('BEGIN IMMEDIATE')
        write('lockededit')
        key(ALT, 0xffc1)
        time.sleep(6)
        check('close waits for a blocked save', windows() and bool(running()))
    if running():
        until('the blocked edit is retried', lambda: read("SELECT 1 FROM notes WHERE blocks LIKE '%lockededit%'"))
        key(ALT, 0xffc1)
        until('it closes after retry', lambda: not running())


def inside(language, scheme):
    """The page itself, with a library to look at, and the things that it must not do."""
    os.environ['LANG'] = os.environ['LANGUAGE'] = language
    subprocess.run(['gsettings', 'set', 'org.gnome.desktop.interface', 'color-scheme', scheme])
    name = language[:2]
    shutil.rmtree(DATA, ignore_errors=True)
    hits = []

    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self): hits.append(self.path); self.send_error(404)
        def log_message(self, *_): pass
    server = http.server.HTTPServer(('127.0.0.1', 0), Server); threading.Thread(target=server.serve_forever, daemon=True).start()
    here = f'http://127.0.0.1:{server.server_port}'
    notes = subprocess.Popen([APP + '-test'], env={**os.environ, 'BONPLAND_INSIDE': '1'},
                             text=True, encoding='utf-8', stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def command(name, value=None):
        print(json.dumps(dict(name=name, value=value)), file=notes.stdin, flush=True)
        ok, result = json.loads(notes.stdout.readline())
        if not ok: raise RuntimeError(result)
        return result

    def js(code): return command('js', code)
    def host(order, /, **args): return js(f"return await new Promise((good, bad) => {{ const id = -Math.ceil(Math.random() * 1e9), old = __notes.reply; __notes.reply = (n, ok, value) => n === id ? (__notes.reply = old, good([ok, value])) : old(n, ok, value); webkit.messageHandlers.notes.postMessage(JSON.stringify({{id, name: {json.dumps(order)}, args: {json.dumps(args)}}})); }})")

    def steps():
        until('the page is ready', lambda: command('state')['ready'] and js("return !!document.querySelector('.strip')"))
        pictures = []
        for i, color in enumerate((0xe08050ff, 0x5090d0ff, 0x60a070ff)):
            pixels = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1200, 800); pixels.fill(color)
            pixels.new_subpixbuf(200, 200, 500, 400).fill(0xffe9b0ff); pixels.savev(f'/tmp/p{i}.png', 'png', [], [])
            pictures.append(host('attach', name=f'p{i}.png', path=f'/tmp/p{i}.png')[1])
        line = lambda text, style='body', **more: {'style': style, 'runs': [{'text': text}], **more}
        image = lambda p: {'style': 'image', 'file': p['id'], 'name': p['name'], 'runs': []}
        work = host('folder_create', name='Work')[1]; host('folder_create', name='Clients', parent=work); host('folder_create', name='Open tasks', query='checklist:open')
        script = Path('/tmp/bad.html'); script.write_text(f'<script>fetch("{here}/html")</script>')
        bad = host('attach', name='bad.html', path=str(script))[1]
        svg = Path('/tmp/bad.svg'); svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="90" height="60"><script>fetch("{here}/svg")</script><image href="{here}/svg-image" width="9" height="9"/><rect width="90" height="60" fill="green"/></svg>')
        drawing = host('attach', name='bad.svg', path=str(svg))[1]
        trip = host('create', blocks=[line('Trip to the coffee region', 'title'), line('Four days in #colombia with the family.'), image(pictures[0]), line('Before leaving', 'heading'), line('Book the hotel', 'checklist', checked=True), line('Rent a car', 'checklist'),
                                      {'style': 'table', 'rows': [[[{'text': 'What'}], [{'text': 'Cost'}]], [[{'text': 'Hotel'}], [{'text': '420'}]]]}, line('gpx export', 'monospaced'), line('The map: https://example.com/map')])[1]['identifier']
        host('pin', identifier=trip, pinned=True)
        for i in range(14): host('create', folder=work, blocks=[line(f'Meeting {i}', 'title'), line('Decisions of today #work'), *([image(pictures[i % 3])] if i % 3 == 0 else [])])
        long = host('create', blocks=[line('A very long note', 'title'), *[line(f'Paragraph {i}. ' + 'Lorem ipsum dolor sit amet. ' * 12) for i in range(5000)]])[1]['identifier']
        js("__notes.event('focus')"); time.sleep(0.8)
        press = lambda *k: (key(*k), time.sleep(0.5))
        row = lambda title: js(f"[...document.querySelectorAll('.row')].find(r => r.innerText.includes({json.dumps(title)})).click()")
        row('Trip to'); time.sleep(0.8); shot(f'{name}-reader')
        check('pictures are drawn', js("return [...document.querySelectorAll('.figure img, .thumb img')].every(i => i.naturalWidth) && !!document.querySelector('.figure img')"))
        check('the lists use smaller copies', list((DATA / 'files').glob('*.thumb')) != [])
        for _ in range(3): press(CONTROL, '+')
        shot(f'{name}-zoom'); strip = js("return document.querySelector('.strip .icon-button').getBoundingClientRect().left")
        check('it zooms', command('state')['zoom'] == 1.33, command('state')['zoom']); check('the window buttons do not cover the page', strip > command('state')['insets']['left'] - 1, [strip, command('state')['insets']]); press(CONTROL, '0')
        press(CONTROL, ALT, 'i'); shot(f'{name}-inspector'); js("document.querySelectorAll('.inspector [role=tab]')[1].click()"); shot(f'{name}-inspector-info')
        check('the inspector fits', js("const a = document.querySelector('.inspector').getBoundingClientRect().right, b = document.querySelector('.inspector-head > .icon-button').getBoundingClientRect().right; return b <= a && [...document.querySelectorAll('.inspector [role=tab]')].every(tab => tab.scrollWidth <= tab.clientWidth)"))
        press(CONTROL, ALT, 'i'); press(CONTROL, '2'); js("document.querySelector('.reader-bar .icon-button').click()"); time.sleep(0.5); shot(f'{name}-gallery'); press(CONTROL, '1')
        press(CONTROL, ','); shot(f'{name}-settings'); key(ESCAPE); time.sleep(0.3)
        press(CONTROL, 'k'); write('meet'); time.sleep(0.5); shot(f'{name}-palette'); key(ESCAPE); time.sleep(0.3)
        js("document.querySelector('.side-row').click()"); time.sleep(0.8); shot(f'{name}-library')
        js("document.querySelectorAll('.side-row')[1].click()"); time.sleep(0.5)
        begin = time.time(); row('A very long note'); until('a very long note opens', lambda: js("return /very long/.test(document.querySelector('.page h1')?.innerText)")); print(f'     5000 paragraphs in {time.time() - begin:.2f} s')
        begin = time.time(); js("document.querySelector('.page').focus()"); write('0123456789'); until('and can be typed in', lambda: '0123456789' in read('SELECT blocks FROM notes WHERE uuid = ?', long)[0][0]); print(f'     ten letters kept in {time.time() - begin:.2f} s'); shot(f'{name}-long')
        if name != 'en': return
        # Links and attachments open in their own application.
        applications = Path.home() / '.local/share/applications'; applications.mkdir(parents=True, exist_ok=True)
        (applications / 'opened.desktop').write_text(f'[Desktop Entry]\nType=Application\nName=Opened\nExec={Path.home()}/opener %u\nMimeType=x-scheme-handler/https;image/png;\n')
        opener = Path.home() / 'opener'; opener.write_text('#!/bin/sh\necho "$1" >> /tmp/opened\n'); opener.chmod(0o755)
        subprocess.run(['update-desktop-database', str(applications)]); subprocess.run(['gio', 'mime', 'x-scheme-handler/https', 'opened.desktop']); subprocess.run(['gio', 'mime', 'image/png', 'opened.desktop'])
        opened = lambda: Path('/tmp/opened').read_text() if Path('/tmp/opened').exists() else ''
        row('Trip to'); time.sleep(0.6); js("document.querySelector('.page [data-url]').click()"); until('a link opens in the browser', lambda: 'https://example.com/map' in opened())
        js("document.querySelector('.figure img').dispatchEvent(new MouseEvent('dblclick', {bubbles: true}))"); answer = host('open_attachment', identifier=pictures[0]['id']); check('an attachment opens', answer[0], answer); until('in its application', lambda: pictures[0]['id'] in opened())
        for url in 'file:///etc/passwd', 'javascript:1', '/etc/passwd': check(f'{url} does not open', host('open_link', url=url)[0] is False)
        # A picture in the clipboard, and a page that wants to run or to read something.
        ev("(() => { const St = imports.gi.St, bytes = imports.gi.GLib.Bytes.new(imports.gi.GLib.file_get_contents('/tmp/p1.png')[1]); St.Clipboard.get_default().set_content(St.ClipboardType.CLIPBOARD, 'image/png', bytes); return 1; })()")
        press(CONTROL, 't'); write('Pasted\n'); time.sleep(0.4); press(CONTROL, 'v')
        until('a picture is pasted', lambda: any(b['style'] == 'image' for b in note('Pasted')))
        Path('/tmp/paste.html').write_text(f'<p>clean <b>bold</b></p><script>fetch("{here}/paste")</script><img src="{here}/pasted-image" onerror="fetch(\'{here}/error\')"><img src="file:///etc/passwd"><iframe src="{here}/frame"></iframe><a href="javascript:fetch(\'{here}/link\')">bad link</a>')
        ev("(() => { const St = imports.gi.St, bytes = imports.gi.GLib.Bytes.new(imports.gi.GLib.file_get_contents('/tmp/paste.html')[1]); St.Clipboard.get_default().set_content(St.ClipboardType.CLIPBOARD, 'text/html', bytes); return 1; })()")
        press(CONTROL, 'v'); until('the text of a page is pasted', lambda: 'clean bold' in text(note('Pasted')) and 'bad link' in text(note('Pasted'))); shot('pasted')
        check('without its code', 'script' not in json.dumps(note('Pasted')) and 'passwd' not in json.dumps(note('Pasted')), note('Pasted'))
        host('create', blocks=[line('Drawing', 'title'), image(drawing), {'style': 'file', 'file': bad['id'], 'name': 'bad.html', 'mime': 'text/html', 'runs': []}]); js("__notes.event('focus')"); time.sleep(0.6); row('Drawing'); time.sleep(0.8)
        check('a drawing is drawn', js("return document.querySelector('.figure img').naturalWidth") == 90)
        for what, code in {'the network': f"return await fetch('{here}/fetch').then(() => 'read', () => 'blocked')", 'other files': "return await new Promise(r => { const i = new Image(); i.onload = () => r('read'); i.onerror = () => r('blocked'); i.src = 'file:///tmp/p1.png'; })",
                           'a path above': "return await new Promise(r => { const i = new Image(); i.onload = () => r('read'); i.onerror = () => r('blocked'); i.src = '/file/..%2f..%2f..%2f..%2f..%2ftmp/p1.png'; })",
                           'an attached page': f"return await new Promise(r => {{ const i = new Image(); i.onload = () => r('read'); i.onerror = () => r('blocked'); i.src = '/file/{bad['id']}'; }})",
                           'code in the text': "const s = document.createElement('script'); s.textContent = 'window.bad = 1'; document.body.append(s); return window.bad ? 'read' : 'blocked'"}.items():
            check(f'{what}: blocked', js(code) == 'blocked')
        js(f"setTimeout(() => location.href = '{here}/moved', 0)"); js(f"setTimeout(() => open('{here}/opened'), 0)"); js("setTimeout(() => location.href = 'file:///etc/passwd', 0)"); time.sleep(1)
        check('the page stays', js('return location.href') == 'bonpland-notes://app/'); check('nothing reached the network', not hits, hits)
        # A disk that cannot be written: it says so, and does not close the first time.
        write('x'); time.sleep(0.6); command('broken', True); js("document.querySelector('.page').focus()"); write('lost?'); time.sleep(0.5); command('close'); time.sleep(1.5); shot('not-written')
        check('it stays open when it cannot write', windows() and notes.poll() is None); command('broken', False); time.sleep(2.5)

    try: steps()
    except Exception as error:
        import traceback; traceback.print_exc(); check('every step', False, repr(error)); shot(f'{name}-stopped')
    if notes.poll() is None: command('close')
    check('it ends', notes.wait(timeout=15) == 0 and not windows())


ev("(() => { const C = imports.gi.Clutter, seat = (C.get_default_backend?.() ?? global.stage.context.get_backend()).get_default_seat(); global.KB = seat.create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE); global.P = seat.create_virtual_device(C.InputDeviceType.POINTER_DEVICE); return 1; })()")
key(SHIFT)
if sys.argv[1] == 'benchmark': benchmark()
elif sys.argv[1] == 'outside': outside()
else: inside(*sys.argv[2:])
sys.stdout.flush(); os._exit(bool(failed))  # Python 3.10 sometimes never ends with the threads of this test
