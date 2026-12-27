"""Scrolling with the wheel button, with the service that was installed and a mouse made with uinput, read by the kernel as any other.
"service" checks the service alone; "shell", the whole way: mouse, service, extension and back. Runs as the user of the desktop."""
import array, fcntl, glob, json, os, select, socket, struct, subprocess, sys, time

EVENT = struct.Struct('llHHi')
SYN, KEY, REL = 0, 1, 2
LEFT, RIGHT, MIDDLE, SPACE = 0x110, 0x111, 0x112, 57
X, Y, HWHEEL, WHEEL, WHEEL_HI, HWHEEL_HI = 0, 1, 6, 8, 11, 12
UNIT = 'bonpland-scroll'


def sudo(*command, **options):
    return subprocess.run(['sudo', *command], check=True, capture_output=True, text=True, **options).stdout


def until(check, what, seconds=8):
    end = time.monotonic() + seconds
    while not (found := check()):
        assert time.monotonic() < end, what
        time.sleep(0.05)
    return found


def node(name):
    """The event device with that name. A container does not get new devices by itself, and an old file there still leads to the device that went away."""
    def find():
        return next((os.path.dirname(os.path.dirname(p)) for p in glob.glob('/sys/class/input/event*/device/name') if open(p).read().strip() == name), None)
    path = '/dev/input/' + os.path.basename(until(find, f'no device {name}'))
    major, minor = open(f'/sys/class/input/{os.path.basename(path)}/dev').read().strip().split(':')
    sudo('sh', '-c', f'mkdir -p /dev/input; udevadm settle -t 3; [ -n "{os.environ.get("HOTPLUG", "")}" ] || {{ rm -f {path}; mknod {path} c {major} {minor}; }}; chmod 666 {path}')
    return path


class Mouse:
    def __init__(self, name, keys=(LEFT, RIGHT, MIDDLE), moves=(X, Y, WHEEL)):
        self.fd = os.open('/dev/uinput', os.O_WRONLY)
        for request, values in ((100, (KEY, REL) if moves else (KEY,)), (101, keys), (102, moves)):
            for value in values:
                fcntl.ioctl(self.fd, 1 << 30 | 4 << 16 | ord('U') << 8 | request, value)
        fcntl.ioctl(self.fd, 1 << 30 | 92 << 16 | ord('U') << 8 | 3, struct.pack('HHHH80sI', 3, 1, 1, 1, name.encode(), 0))
        fcntl.ioctl(self.fd, ord('U') << 8 | 1)
        self.path = node(name)

    def send(self, *events):
        for event in (*events, (SYN, 0, 0)):
            os.write(self.fd, EVENT.pack(0, 0, *event))

    def move(self, x=0, y=0):
        self.send(*[(REL, code, value) for code, value in ((X, x), (Y, y)) if value])

    def click(self, button=MIDDLE, held=0.05, drag=0):
        self.send((KEY, button, 1))
        time.sleep(held / 2)
        if drag:
            self.move(y=drag)
        time.sleep(held / 2)
        self.send((KEY, button, 0))


class Reader:
    """Another program that reads a device, as the desktop does."""
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)

    def read(self, seconds=0.3):
        found, end = [], time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if select.select([self.fd], [], [], left)[0]:
                found += [event[2:] for event in EVENT.iter_unpack(os.read(self.fd, EVENT.size * 64)) if event[2] != SYN]
        return found


def output():
    """What the service scrolls with. After a restart the old one may still be going away."""
    def find():
        try:
            return Reader(node('bonpland scroll'))
        except OSError:
            return None
    return until(find, 'the service has no device')


def restart():
    sudo('systemctl', 'reset-failed', UNIT)
    sudo('systemctl', 'restart', UNIT)
    until(lambda: os.path.exists('/run/bonpland-scroll/socket'), 'the service does not start')
    return output()


def pid():
    return sudo('systemctl', 'show', '-P', 'MainPID', UNIT).strip()


def service(mouse, combo, keyboard):
    seen, wheel = Reader(mouse.path), restart()

    def connect():
        client = socket.socket(socket.AF_UNIX)
        client.settimeout(1)
        client.connect('/run/bonpland-scroll/socket')
        return client

    def said(client, seconds=0.4):
        client.settimeout(seconds)
        try:
            return client.recv(99)
        except (TimeoutError, socket.timeout):
            return None

    def start(factor='1'):
        mouse.click()
        assert said(client) == b'click\n'
        client.send(f'start {factor}\n'.encode())
        time.sleep(0.1)
        seen.read(0.1)

    opened = sudo('sh', '-c', f'readlink /proc/{pid()}/fd/*').split()
    assert mouse.path in opened and combo.path in opened and keyboard.path not in opened, opened
    print('ok  it opens the mice and not the keyboard')

    stranger = "import socket; s = socket.socket(socket.AF_UNIX); s.settimeout(2); s.connect('/run/bonpland-scroll/socket'); print(s.recv(9))"
    client = connect()
    assert sudo('-u', 'nobody', 'python3', '-c', stranger).strip() == "b''"
    mouse.click()
    assert said(client) == b'click\n'
    print('ok  only the user of the screen may connect, and nobody else takes their place')

    wakeups = lambda: sum(int(line.split()[1]) for line in open(f'/proc/{pid()}/status') if 'ctxt' in line)
    before = wakeups()
    for _ in range(2000):
        mouse.move(1, 1)
    combo.send((KEY, SPACE, 1)); combo.send((KEY, SPACE, 0))
    time.sleep(0.2)
    print('ok  woken up', wakeups() - before, 'times by 2000 movements and a key')
    assert wakeups() - before < 5 and said(client) is None

    mouse.click(held=0.6)
    mouse.click(drag=60)
    mouse.click(LEFT)
    assert said(client) is None
    print('ok  holding, dragging and the other buttons are not a click of the wheel')

    seen.read(0.1)
    start()
    mouse.move(y=10)
    assert wheel.read() == []
    mouse.move(y=140)
    down = wheel.read(1)
    fine = sum(value for _, code, value in down if code == WHEEL_HI)
    assert down[0] == (REL, WHEEL_HI, -65) or down[0][2] <= -64, down[:3]
    assert fine < -200 and {code for _, code, _ in down} == {WHEEL, WHEEL_HI}, (fine, down[:5])
    assert abs(sum(value for _, code, value in down if code == WHEEL) * 120 - fine) < 120
    mouse.move(y=150)
    faster = sum(value for _, code, value in wheel.read(1) if code == WHEEL_HI)
    assert faster < fine * 2, (fine, faster)
    mouse.move(y=-600)
    assert sum(value for _, code, value in wheel.read() if code == WHEEL_HI) > 100
    mouse.move(x=700, y=300)
    wheel.read(0.1)
    assert {code for _, code, value in wheel.read() if value > 0} == {HWHEEL, HWHEEL_HI}
    assert seen.read(0.1) == [], 'the pointer moved'
    print('ok  it scrolls down', -fine, 'then', -faster, 'units a second, up and sideways, with the pointer still')

    mouse.click(LEFT)
    assert said(client) == b'stop\n'
    assert seen.read() == [], 'the click that stops it reached the desktop'
    wheel.read(0.1)
    mouse.move(5, 5)
    assert seen.read(0.1) == [(REL, X, 5), (REL, Y, 5)] and wheel.read(0.1) == []
    print('ok  a click stops it and reaches nobody; the mouse is back')

    start('-0.5')
    mouse.move(y=200)
    assert sum(value for _, code, value in wheel.read() if code == WHEEL_HI) > 60
    client.send(b'stop\n')
    time.sleep(0.1)
    mouse.move(5)
    assert (REL, X, 5) in seen.read(0.1)
    for text in b'start nan\n', b'start\n', b'start x\n', b'start 1\n', b'\xff\n':
        client.send(text) # nothing was clicked
    while said(client):
        pass
    mouse.move(5)
    assert (REL, X, 5) in seen.read(0.1)
    print('ok  natural scrolling, "stop" and nonsense')

    start()
    combo.click(RIGHT)
    assert said(client) == b'stop\n'
    start()
    client.close()
    time.sleep(0.1)
    mouse.move(5)
    assert (REL, X, 5) in seen.read(0.1)
    print('ok  another mouse stops it, and so does losing the extension')

    client = connect()
    start()
    mouse.move(y=100)
    assert seen.read(0.1) == []
    sudo('systemctl', 'kill', '-s', 'KILL', UNIT)
    time.sleep(0.1)
    mouse.move(5)
    assert (REL, X, 5) in seen.read(0.1)
    until(lambda: pid() != '0' and subprocess.run(['systemctl', 'is-active', '-q', UNIT]).returncode == 0, 'it did not come back')
    print('ok  kill -9 gives the mouse back, and the service returns')

    time.sleep(0.5)
    client = connect()
    late = Mouse('late mouse')
    until(lambda: late.path in sudo('sh', '-c', f'readlink /proc/{pid()}/fd/*').split(), 'a mouse plugged later is not seen') if os.environ.get('HOTPLUG') else restart()
    client = connect()
    late.click()
    assert said(client) == b'click\n'
    client.send(b'start 1\n')
    time.sleep(0.1)
    os.close(late.fd)
    assert said(client) == b'stop\n'
    mouse.click()
    assert said(client) == b'click\n'
    print('ok  unplugging the mouse stops it, and the others go on')

    client.sendall(b'start 1\n')
    time.sleep(.1)
    seen.read(.1)
    client.sendall(b'st')
    assert said(client, .1) is None
    client.sendall(b'op\n')
    assert said(client) == b'stop\n', 'split stop did not release the mouse'
    mouse.move(5)
    assert (REL, X, 5) in seen.read(.1)
    print('ok  a stop split across socket reads releases the mouse')
    print(sudo('systemd-analyze', 'security', '--no-pager', UNIT).splitlines()[-1])


def shell(mouse):
    seen, wheel = Reader(mouse.path), restart()

    def js(code):
        out = subprocess.run(['gdbus', 'call', '--session', '--timeout', '20', '-d', 'org.gnome.Shell', '-o', '/org/gnome/Shell',
                              '-m', 'org.gnome.Shell.Eval', f'JSON.stringify({code})'], check=True, capture_output=True, text=True).stdout.strip()
        assert out.startswith("(true, "), (code, out)
        text = out[len("(true, "):-1]
        return json.loads(json.loads(text[1:-1] if text[0] == "'" else text)) if text not in ("''", '""') else None

    scroll = "Main.extensionManager.lookup('bonpland@eyverop').stateObj._parts.find(p => p.constructor.name === 'Scroll')"
    window = "global.get_window_actors().find(a => /nautilus/i.test(a.meta_window.get_wm_class() ?? '')).meta_window"
    shown = lambda: js(f'!!{scroll}._indicator')
    js(f"""(() => {{ const seat = (imports.gi.Clutter.get_default_backend?.() ?? global.stage.get_context().get_backend()).get_default_seat(); // the second one, since GNOME 51
      global.testPointer = seat.create_virtual_device(imports.gi.Clutter.InputDeviceType.POINTER_DEVICE);
      global.testKeys = seat.create_virtual_device(imports.gi.Clutter.InputDeviceType.KEYBOARD_DEVICE);
      Main.overview.hide(); {window}.activate(global.get_current_time());
      const r = {window}.get_frame_rect(); // in the middle, where the overview shows it too: GNOME 46 opens it on the left
      {window}.move_frame(true, (global.stage.width - r.width) >> 1, (global.stage.height - r.height) >> 1); return 1; }})()""")
    time.sleep(1)

    def screenshot(name):
        subprocess.run(['gdbus', 'call', '--session', '-d', 'org.gnome.Shell', '-o', '/org/gnome/Shell/Screenshot', '-m', 'org.gnome.Shell.Screenshot.Screenshot', 'false', 'false', f'/out/{name}.png'], check=True, capture_output=True)

    def point(x, y):
        def there(): # more than once: the barriers of the corner of the screen, where it starts, can hold the first one
            js(f'[global.testPointer.notify_absolute_motion(global.get_current_time() * 1000, {x}, {y})]')
            time.sleep(0.3)
            return max(abs(a - b) for a, b in zip(js('global.get_pointer()'), (x, y))) < 2
        until(there, f'the pointer does not reach {x}, {y}')

    until(lambda: js(f'!!{scroll}._connection'), 'the extension does not connect', 12)
    x, y, width, height = js(f'(r => [r.x, r.y, r.width, r.height])({window}.get_frame_rect())')
    middle = x + width // 2, y + height // 2

    point(*middle)
    began = time.monotonic()
    mouse.click(held=0.02)
    until(shown, 'no indicator over Files')
    print(f'ok  the indicator is there {(time.monotonic() - began) * 1000:.0f} ms after the click began, measuring included')
    time.sleep(0.3)
    place = js(f'(i => [...i.get_transformed_position(), ...i.get_transformed_size()])({scroll}._indicator)')
    assert abs(place[0] + place[2] / 2 - middle[0]) < 2 and abs(place[1] + place[3] / 2 - middle[1]) < 2, (place, middle)
    screenshot('scroll')
    seen.read(0.1)
    mouse.move(y=150)
    assert sum(value for _, code, value in wheel.read(0.5) if code == WHEEL_HI) < -64 and seen.read(0.1) == []
    mouse.click()
    until(lambda: not shown(), 'a click does not hide it')
    assert seen.read(0.1) == []
    print('ok  over Files it scrolls, and a click ends it')

    # A window without the keyboard gets it with the same click, sometimes after the scrolling began.
    js('[global.stage.set_key_focus(null), global.display.unset_input_focus(global.get_current_time())]')
    until(lambda: js('global.display.focus_window === null'), 'Files keeps the keyboard')
    mouse.click()
    until(shown, 'no indicator over a window without the keyboard')
    js(f'[{window}.activate(global.get_current_time())]')
    time.sleep(0.5)
    assert shown(), 'giving the keyboard to the window ends the scrolling'
    mouse.click()
    print('ok  it goes on when the window under it gets the keyboard')

    # Files must not open the file under the click. This shell has no real mouse, so the click comes from its virtual one.
    apps, many, mark = (os.path.expanduser(p) for p in ('~/.local/share/applications', '~/many', '~/opened'))
    os.makedirs(many)
    for n in range(100, 400):
        open(f'{many}/file {n}.txt', 'w').write('text')
    open(f'{apps}/opened.desktop', 'w').write(f'[Desktop Entry]\nType=Application\nName=opened\nExec=touch {mark}\nMimeType=text/plain;\n')
    subprocess.run(['gio', 'mime', 'text/plain', 'opened.desktop'], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['gsettings', 'set', 'org.gnome.nautilus.preferences', 'default-folder-viewer', 'list-view'], check=True)
    subprocess.Popen(['nautilus', '--new-window', many], env={**os.environ, 'WAYLAND_DISPLAY': 'wayland-0'}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    files = "global.get_window_actors().map(a => a.meta_window).find(w => w.title === 'many')"
    until(lambda: js(f'!!{files}'), 'Files does not open the folder', 20)
    time.sleep(3)
    js(f'[{files}.activate(global.get_current_time())]')
    left, top, wide, high = js(f'(r => [r.x, r.y, r.width, r.height])({files}.get_frame_rect())')
    point(left + wide * 3 // 5, top + high // 2)

    def names(): # of the files, away from the pointer
        screenshot('scrolled')
        return subprocess.run(['convert', '/out/scrolled.png', '-crop', f'{wide // 8}x{high // 2}+{left + wide * 3 // 10}+{top + high // 3}', 'rgb:-'], check=True, capture_output=True).stdout

    mouse.click()
    until(shown, 'no indicator over the files')
    time.sleep(0.5)
    before = names()
    assert before and before == names(), 'Files does not stay still'
    js('[1, 2, 3].map(() => global.testPointer.notify_discrete_scroll(global.get_current_time() * 1000, imports.gi.Clutter.ScrollDirection.DOWN, imports.gi.Clutter.ScrollSource.WHEEL))')
    until(lambda: names() != before, 'the window does not get the wheel while the pointer is hidden')
    mouse.click()
    until(lambda: not shown(), 'a click does not hide it')
    print('ok  the files move')

    def press(button, times=1):
        for state in ('PRESSED', 'RELEASED') * times:
            js(f'[global.testPointer.notify_button(global.get_current_time() * 1000, {button}, imports.gi.Clutter.ButtonState.{state})]')
        time.sleep(2)
        return os.path.exists(mark)

    assert not press(2), 'Files opened the file under the wheel'
    assert press(1, 2), 'the test does not open files'
    pid = js(f'{files}.get_pid()')
    assert 'libbonpland-files' in open(f'/proc/{pid}/maps').read()
    print('ok  Files opens files with a double click and not with the wheel')
    js(f'[{files}.delete(global.get_current_time())]')
    time.sleep(1)
    js(f'[{window}.activate(global.get_current_time())]')
    point(*middle)

    def works(what):
        until(lambda: not shown(), f'{what} does not hide it')
        seen.read(0.1)
        mouse.move(5)
        assert (REL, X, 5) in seen.read(0.2), f'{what} does not give the mouse back'
        print('ok ', what, 'ends it')

    def again():
        mouse.click()
        until(shown, 'no indicator')

    again()
    js('[global.testKeys.notify_keyval(global.get_current_time() * 1000, imports.gi.Clutter.KEY_Escape, imports.gi.Clutter.KeyState.PRESSED), global.testKeys.notify_keyval(global.get_current_time() * 1000, imports.gi.Clutter.KEY_Escape, imports.gi.Clutter.KeyState.RELEASED)]')
    works('Escape')
    again()
    js('[Main.overview.show()]')
    works('the overview')
    mouse.click()
    time.sleep(0.4)
    assert not shown()
    js('[Main.overview.hide()]')
    time.sleep(1)
    print('ok  nothing in the overview')

    # There the same button opens the window under it. Without animations the overview is gone before the service tells of the click.
    subprocess.run(['gsettings', 'set', 'org.gnome.desktop.interface', 'enable-animations', 'false'], check=True)
    js('[Main.overview.show()]')
    time.sleep(1)
    assert js('Main.overview.visible'), 'the overview does not open'
    js("['PRESSED', 'RELEASED'].map(state => global.testPointer.notify_button(global.get_current_time() * 1000, 2, imports.gi.Clutter.ButtonState[state]))")
    mouse.click(held=0.02)
    time.sleep(0.4)
    assert not js('Main.overview.visible'), 'the wheel button does not open the window'
    assert not shown(), 'the click that leaves the overview also scrolls'
    time.sleep(0.6)
    again()
    mouse.click()
    until(lambda: not shown(), 'a click does not hide it')
    subprocess.run(['gsettings', 'reset', 'org.gnome.desktop.interface', 'enable-animations'], check=True)
    print('ok  leaving the overview with the wheel button only opens the window')

    again()
    js(f'[{window}.minimize()]')
    works('losing the window')
    js(f'[{window}.unminimize(), {window}.activate(global.get_current_time())]')
    time.sleep(1.5)

    point(960, 8)
    mouse.click()
    time.sleep(0.4)
    assert not shown()
    point(*middle)
    js(f'[{window}.make_fullscreen()]')
    time.sleep(1)
    mouse.click()
    time.sleep(0.4)
    assert not shown()
    js(f'[{window}.unmake_fullscreen()]')
    time.sleep(1)
    print('ok  nothing over the bar nor in full screen')

    again()
    sudo('systemctl', 'kill', '-s', 'KILL', UNIT)
    works('the death of the service')
    until(lambda: js(f'!!{scroll}._connection'), 'it does not connect again', 15)
    again()
    js(f'[{scroll}.disable()]')
    time.sleep(0.3)
    seen.read(0.1)
    mouse.move(5)
    assert (REL, X, 5) in seen.read(0.2)
    js(f'[{scroll}.enable()]')
    print('ok  it connects again by itself, and turning the extension off gives the mouse back')


sudo('chmod', '666', '/dev/uinput')
sudo('sh', '-c', f'mkdir -p /run/systemd/seats; echo ACTIVE_UID={os.getuid()} > /run/systemd/seats/seat0') # there is no screen, so nobody is on it
mice = Mouse('test mouse'), Mouse('test receiver', (LEFT, RIGHT, MIDDLE, SPACE)), Mouse('test keyboard', (SPACE,), ())
try:
    service(*mice) if sys.argv[1] == 'service' else shell(mice[0])
except BaseException:
    print(subprocess.run(['sudo', 'journalctl', '-u', UNIT, '-n', '30', '--no-pager'], capture_output=True, text=True).stdout)
    raise
