#!/usr/bin/python3
"""The window of Notes. The page (index.html) draws everything; store.py keeps it. Nothing here reaches the network."""
import base64
import json
import os
import re
import signal
import sys
import time
import traceback
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import gi

gi.require_version('Gdk', '4.0')
gi.require_version('Gtk', '4.0')
gi.require_version('WebKit', '6.0')
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, WebKit  # noqa: E402

from store import NotesError, Store  # noqa: E402

ID = 'top.eyver.bonpland.Notes'
HERE = Path(__file__).resolve().parent
PAGE = 'bonpland-notes://app/'
STRIP = 52  # the height of the top of the page, --strip in style.css
MENU = {getattr(WebKit.ContextMenuAction, name) for name in ('CUT', 'COPY', 'PASTE', 'PASTE_AS_PLAIN_TEXT', 'DELETE', 'SELECT_ALL', 'INSERT_EMOJI', 'SPELLING_GUESS', 'NO_GUESSES_FOUND', 'IGNORE_SPELLING', 'LEARN_SPELLING')}
CSS = '''
window.notes { background: #ffffff; }
window.notes.dark { background: #1f1f21; }
window.notes > overlay { border-radius: inherit; }
window.notes.csd { border-radius: 26px; }
window.notes.maximized, window.notes.fullscreen, window.notes.tiled, window.notes.tiled-left, window.notes.tiled-right { border-radius: 0; }
window.notes headerbar { min-height: 0; padding: 0; margin: 0; background: none; border: none; box-shadow: none; }
'''


def thumbnail(source, target):
    """A smaller copy for the lists; a small picture, or one that cannot be read here, is shown as it is."""
    try:
        if max(GdkPixbuf.Pixbuf.get_file_info(source)[1:]) <= 520:
            return False
        small = GdkPixbuf.Pixbuf.new_from_file_at_scale(source, 520, 520, True)
        partial = os.path.join(os.path.dirname(target), '.partial')
        (small.apply_embedded_orientation() or small).savev(partial, 'png', [], [])
        os.replace(partial, target)
        return True
    except GLib.Error:
        return False


def launch(uri):
    try:
        Gio.AppInfo.launch_default_for_uri(uri, Gdk.Display.get_default().get_app_launch_context())
    except GLib.Error as error:
        raise NotesError('No application opens this.') from error


class Notes(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window = None
        self.ready = False  # the page listens
        self.waiting = []
        self.closing = 0
        self.crashed = 0

    def do_command_line(self, line):
        names = line.get_arguments()[1:]
        self.do_activate()
        paths = [path for name in names if name != '--new' and (path := line.create_file_for_arg(name).get_path())]
        if paths:
            self.tell('open', paths)
        if '--new' in names:
            self.tell('command', 'new-tab')
        return 0

    def do_activate(self):
        if not self.window:
            self.build()
        self.window.present()

    # The storage works in one thread of its own, in order, so that a big file does not stop the window.

    def ask(self, work):
        return self.pool.submit(lambda: work(self.opening.result()))

    def build(self):
        self.pool = ThreadPoolExecutor(1)
        self.language = GLib.get_language_names()[0]
        folder = Path(GLib.get_user_data_dir(), 'bonpland-notes')
        first = {'es': 'Notas', 'zh': '备忘录'}.get(self.language[:2], 'Notes')

        def open_store():
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            return Store(folder, downloads=GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD), first_folder=first, thumbnail=thumbnail)
        self.opening = self.pool.submit(open_store)

        context = WebKit.WebContext()
        context.register_uri_scheme('bonpland-notes', self.serve)
        context.get_security_manager().register_uri_scheme_as_secure('bonpland-notes')
        context.set_spell_checking_languages(list(dict.fromkeys(name.partition('.')[0] for name in (self.language, 'en_US') if name != 'C')))
        context.set_spell_checking_enabled(True)
        manager = WebKit.UserContentManager()
        manager.connect('script-message-received::notes', self.received)
        manager.register_script_message_handler('notes', None)
        self.view = WebKit.WebView(web_context=context, network_session=WebKit.NetworkSession.new_ephemeral(), user_content_manager=manager, hexpand=True, vexpand=True,
                                   settings=WebKit.Settings(enable_media=False, enable_webgl=False, enable_webaudio=False, enable_page_cache=False, enable_dns_prefetching=False))
        self.view.connect('decide-policy', self.decide)
        self.view.connect('context-menu', self.context_menu)
        self.view.connect('web-process-terminated', self.crash)
        self.view.set_opacity(0)  # until the page has its colours
        self.view.load_uri(PAGE)

        self.handle = Gtk.WindowHandle(halign=Gtk.Align.START, valign=Gtk.Align.START)
        overlay = Gtk.Overlay(child=self.view, overflow=Gtk.Overflow.HIDDEN)
        overlay.add_overlay(self.handle)
        self.controls = {}
        for name, side in ('left', Gtk.PackType.START), ('right', Gtk.PackType.END):
            controls = self.controls[name] = Gtk.WindowControls(side=side, valign=Gtk.Align.CENTER)
            bar = Gtk.Box(css_name='headerbar', halign=getattr(Gtk.Align, side.value_nick.upper()), valign=Gtk.Align.START)  # themes only draw the buttons inside one
            bar.append(controls)
            overlay.add_overlay(bar)
            controls.connect('notify::empty', lambda *_: self.tell('insets', self.insets()))

        style = Gtk.CssProvider()
        style.load_from_data(CSS.encode())
        # Above the theme, which bonpland puts where the user's own style goes.
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), style, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.window = Gtk.ApplicationWindow(application=self, title='Notes', icon_name=ID, child=overlay, titlebar=Gtk.Box(visible=False), width_request=480, height_request=360)
        self.window.add_css_class('notes')  # css_classes= would take away the ones of GTK, and with them the corners and the shadow
        self.desktop = Gio.Settings.new('org.gnome.desktop.interface')
        self.desktop.connect('changed::color-scheme', lambda *_: self.tell('dark', self.dark()))
        self.paint(self.dark())
        try:
            place, zoom = self.ask(lambda store: (store.get('window'), store.get('zoom', 1))).result()
        except Exception:  # the page will say why
            place, zoom = None, 1
        self.window.set_default_size(*(place or [1180, 760])[:2])
        if place and place[2]:
            self.window.maximize()
        self.zoom(zoom)
        self.window.connect('close-request', self.close)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect('key-pressed', self.cycle)
        self.window.add_controller(keys)
        self.window.connect('notify::is-active', lambda window, _: self.tell('focus' if window.is_active() else 'flush') if self.ready else None)
        self.connect('query-end', lambda _: self.tell('flush') if self.ready else None)
        signal.signal(signal.SIGTERM, lambda *_: self.window and self.window.close())
        self.view.grab_focus()

    def dark(self):
        return self.desktop.get_string('color-scheme') == 'prefer-dark'

    def paint(self, dark):
        color = Gdk.RGBA()
        color.parse('#1f1f21' if dark else '#ffffff')
        self.view.set_background_color(color)
        (self.window.add_css_class if dark else self.window.remove_css_class)('dark')
        settings = Gtk.Settings.get_default()
        if settings.find_property('gtk-interface-color-scheme'):  # GTK 4.20
            settings.props.gtk_interface_color_scheme = Gtk.InterfaceColorScheme.DARK if dark else Gtk.InterfaceColorScheme.LIGHT
        else:
            settings.props.gtk_application_prefer_dark_theme = dark

    def zoom(self, level):
        self.view.set_zoom_level(level)
        for controls in self.controls.values():
            controls.get_parent().set_size_request(-1, round(STRIP * level))
        self.handle.set_size_request(-1, round(STRIP * level))
        self.tell('insets', self.insets())

    def insets(self):
        """How much of the top of the page the window buttons cover, in its own pixels."""
        level = self.view.get_zoom_level()
        return {name: 8 if controls.get_empty() else round(controls.get_parent().measure(Gtk.Orientation.HORIZONTAL, -1)[1] / level) + 4 for name, controls in self.controls.items()}

    def cycle(self, _keys, key, _code, state):
        """Ctrl+Tab stops here: the WebView would give it to a text field that it hides, and the focus would leave the page."""
        if key not in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) or not state & Gdk.ModifierType.CONTROL_MASK:
            return False
        self.tell('cycle', -1 if state & Gdk.ModifierType.SHIFT_MASK else 1)
        return True

    def close(self, _):
        """The page writes what is left and answers "closed"; it never asks."""
        if not self.ready:
            self.leave()
        elif not self.closing:
            self.closing = GLib.timeout_add_seconds(5, self.leave)
            self.tell('close')
        return True

    def leave(self):
        window, self.window, self.ready, self.closing = self.window, None, False, 0
        place = [*window.get_default_size(), window.is_maximized()]
        self.ask(lambda store: store.put('window', place))
        self.pool.shutdown()  # waits for it
        window.destroy()

    # Talking with the page

    def tell(self, kind, data=None):
        if not self.ready:
            self.waiting.append((kind, data))
            return
        self.script(f'__notes.event({json.dumps(kind)}, {json.dumps(data)})')

    def script(self, code):
        if self.window:
            self.view.evaluate_javascript(code, -1, None, None, None, None)

    def received(self, _, value):
        if not self.window:
            return
        request = json.loads(value.to_string())
        name, args = request['name'], request['args']
        own = getattr(self, 'page_' + name, None)
        try:
            result = own(**args) if own else self.ask(lambda store: store.call(name, args))
        except NotesError as error:
            result = Future()
            result.set_exception(error)
        if not isinstance(result, Future):
            result, value = Future(), result
            result.set_result(value)
        result.add_done_callback(lambda result: GLib.idle_add(self.answer, request['id'], result, priority=GLib.PRIORITY_DEFAULT))

    def answer(self, number, result):
        error = result.exception()
        if error and not isinstance(error, NotesError):
            traceback.print_exception(type(error), error, error.__traceback__)
        self.script(f'__notes.reply({number}, {json.dumps(not error)}, {json.dumps(str(error) if error else result.result())})')

    def page_start(self):
        self.ready = False
        more = {'language': self.language, 'dark': self.dark(), 'insets': self.insets()}
        return self.ask(lambda store: store.do_start() | more)

    def page_look(self, dark):
        self.paint(dark)
        self.view.set_opacity(1)
        if not self.ready:
            self.ready = True
            waiting, self.waiting = self.waiting, []
            for event in waiting:
                self.tell(*event)

    def page_strip(self, x, width):
        level = self.view.get_zoom_level()
        self.handle.set_margin_start(round(x * level))
        self.handle.set_size_request(round(width * level), round(STRIP * level))

    def page_closed(self):
        self.page_stay()
        GLib.idle_add(self.leave)

    def page_stay(self):
        """Something could not be written: the window stays to show it, and closes the next time."""
        if self.closing:
            GLib.source_remove(self.closing)
        self.closing = 0

    def page_zoom(self, by):
        level = min(3, max(0.5, round(self.view.get_zoom_level() * 1.1 ** by, 2))) if by else 1
        self.zoom(level)
        return self.ask(lambda store: store.put('zoom', level))

    def page_open_link(self, url):
        if not re.match(r'(https?://|mailto:|tel:)', url, re.I):
            raise NotesError('No application opens this.')
        launch(url)

    def page_open_attachment(self, identifier):
        launch(self.ask(lambda store: store.file(identifier)[1].as_uri()).result())

    def page_licences(self):
        self.tell('open', [str(HERE / 'LICENSE'), str(HERE / 'THIRD_PARTY_LICENSES.txt')])

    def page_copy(self, text):
        self.window.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(GObject.Value(str, text)))

    def page_clipboard_image(self):
        result = Future()

        def attach(texture):
            try:
                result.set_result(self.opening.result().do_attach('image.png', base64.b64encode(texture.save_to_png_bytes().get_data())))
            except Exception as error:
                result.set_exception(error)

        def arrived(clipboard, reply):
            try:
                texture = clipboard.read_texture_finish(reply)
            except GLib.Error:
                texture = None
            if texture:
                self.pool.submit(attach, texture)
            else:
                result.set_result(None)
        self.window.get_clipboard().read_texture_async(None, arrived)
        return result

    def page_choose_open(self, title):
        return self.choose(title, Gtk.FileChooserAction.OPEN)

    def page_choose_save(self, title, name):
        return self.choose(title, Gtk.FileChooserAction.SAVE, name)

    def choose(self, title, action, name=None):
        result = Future()
        chooser = Gtk.FileChooserNative(title=title, action=action, transient_for=self.window, modal=True, select_multiple=not name)
        if name:
            chooser.set_current_name(name)

        def chosen(_, response):
            paths = [file.get_path() for file in chooser.get_files()] if response == Gtk.ResponseType.ACCEPT else []
            result.set_result((paths or [None])[0] if name else [path for path in paths if path])
            chooser.destroy()
        chooser.connect('response', chosen)
        chooser.show()
        return result

    # The page itself

    def serve(self, request):
        """The page and the pictures of the notes: nothing else can be read from here."""
        def send(result):
            try:
                mime, path = result.result()
                file = Gio.File.new_for_path(str(path))
                request.finish(file.read(None), file.query_info('standard::size', Gio.FileQueryInfoFlags.NONE, None).get_size(), mime)
            except (NotesError, GLib.Error) as error:
                request.finish_error(GLib.Error.new_literal(Gio.io_error_quark(), str(error), Gio.IOErrorEnum.NOT_FOUND))

        def picture(store):
            mime, path = store.picture(name, small)
            if not mime.startswith('image/'):
                raise NotesError('This attachment is missing.')
            return mime, path
        path, small = request.get_path(), request.get_uri().endswith('?small')
        kind, _, name = path[1:].partition('/')
        if kind == 'file':
            self.ask(picture).add_done_callback(lambda result: GLib.idle_add(send, result, priority=GLib.PRIORITY_DEFAULT))
        else:
            page = Future()
            page.set_result(('text/html', HERE / 'index.html')) if path == '/' else page.set_exception(NotesError(path))
            send(page)

    def decide(self, _, decision, kind):
        if kind == WebKit.PolicyDecisionType.RESPONSE or (kind == WebKit.PolicyDecisionType.NAVIGATION_ACTION and decision.get_navigation_action().get_request().get_uri() == PAGE):
            return False
        decision.ignore()
        return True

    def context_menu(self, _, menu, *_rest):
        for item in menu.get_items():
            if item.get_stock_action() not in MENU:
                menu.remove(item)
        return not menu.get_n_items()

    def crash(self, *_):
        """What was written is on the disk; the page starts again from it."""
        self.ready = False
        if time.monotonic() - self.crashed > 10:
            self.crashed = time.monotonic()
            self.view.load_uri(PAGE)


if __name__ == '__main__':
    GLib.set_prgname(ID)
    GLib.set_application_name('Notes')
    sys.exit(Notes().run(sys.argv))
