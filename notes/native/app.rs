//! GTK owns the frame and WebKit draws the original page. Only the worker touches SQLite.
use super::{flag, s, store::Store, Result, V};
use gtk::{gdk, gio, prelude::*};
use serde_json::json;
use std::{
    cell::{Cell, RefCell},
    path::PathBuf,
    rc::Rc,
    sync::mpsc,
    time::{Duration, Instant},
};
use webkit6::{self as web, prelude::*};

const ID: &str = "top.eyver.bonpland.Notes";
const PAGE: &str = "bonpland-notes://app/";
const STRIP: f64 = 52.;
const STYLE: &str = include_str!("window.css");
fn trace(stage: &str) {
    if std::env::var_os("NOTES_PROFILE").is_some() {
        eprintln!("profile {} {stage}", glib::monotonic_time());
    }
}
fn here() -> PathBuf {
    std::env::current_exe()
        .unwrap()
        .parent()
        .unwrap()
        .to_owned()
}
fn language() -> String {
    glib::language_names()
        .first()
        .map(ToString::to_string)
        .unwrap_or_else(|| "C".into())
}
type Work = Box<dyn FnOnce(&Result<Store>) + Send>;

struct Worker(mpsc::Sender<Work>);
impl Worker {
    fn open() -> Self {
        let (tx, rx) = mpsc::channel::<Work>();
        let language = language();
        std::thread::spawn(move || {
            let first = match language.get(..2) {
                Some("es") => "Notas",
                Some("zh") => "备忘录",
                _ => "Notes",
            };
            let downloads = glib::user_special_dir(glib::UserDirectory::Downloads)
                .unwrap_or_else(|| glib::home_dir().join("Downloads"));
            trace("db-open");
            let store = Store::open(
                glib::user_data_dir().join("bonpland-notes"),
                downloads,
                first,
            );
            trace("db-ready");
            for task in rx {
                task(&store);
            }
        });
        Self(tx)
    }
    fn submit<T: Send + 'static>(
        &self,
        work: impl FnOnce(&Store) -> Result<T> + Send + 'static,
        done: impl FnOnce(Result<T>) + Send + 'static,
    ) {
        let _ = self.0.send(Box::new(move |store| {
            done(match store {
                Ok(store) => work(store),
                Err(e) => Err(e.to_string().into()),
            });
        }));
    }
    fn wait<T: Send + 'static>(
        &self,
        work: impl FnOnce(&Store) -> Result<T> + Send + 'static,
    ) -> Result<T> {
        let (tx, rx) = mpsc::channel();
        self.submit(work, move |r| {
            let _ = tx.send(r);
        });
        rx.recv()?
    }
    async fn ask<T: Send + 'static>(
        &self,
        work: impl FnOnce(&Store) -> Result<T> + Send + 'static,
    ) -> Result<T> {
        let (tx, rx) = futures_channel::oneshot::channel();
        self.submit(work, move |r| {
            let _ = tx.send(r);
        });
        rx.await?
    }
}

pub struct Notes {
    pub window: gtk::ApplicationWindow,
    pub view: web::WebView,
    pub ready: Cell<bool>,
    #[cfg(feature = "test-driver")]
    pub broken: Cell<bool>,
    controls: [gtk::WindowControls; 2],
    handle: gtk::WindowHandle,
    desktop: gio::Settings,
    worker: Worker,
    waiting: RefCell<Vec<(String, V)>>,
    closing: RefCell<Option<glib::SourceId>>,
    crashed: Cell<Option<Instant>>,
    left: Cell<bool>,
}

fn policy(view: &web::WebView) {
    view.connect_decide_policy(|_, decision, kind| {
        if kind == web::PolicyDecisionType::Response {
            return false;
        }
        if kind == web::PolicyDecisionType::NavigationAction
            && decision
                .downcast_ref::<web::NavigationPolicyDecision>()
                .and_then(|d| d.navigation_action())
                .and_then(|mut a| a.request())
                .and_then(|r| r.uri())
                .as_deref()
                == Some(PAGE)
        {
            return false;
        }
        decision.ignore();
        true
    });
    view.connect_context_menu(|_, menu, _| {
        use web::ContextMenuAction::*;
        for item in menu.items() {
            if !matches!(
                item.stock_action(),
                Cut | Copy
                    | Paste
                    | PasteAsPlainText
                    | Delete
                    | SelectAll
                    | InsertEmoji
                    | SpellingGuess
                    | NoGuessesFound
                    | IgnoreSpelling
                    | LearnSpelling
            ) {
                menu.remove(&item);
            }
        }
        menu.n_items() == 0
    });
}
impl Notes {
    fn build(app: &gtk::Application) -> Rc<Self> {
        trace("build");
        let worker = Worker::open();
        let context = web::WebContext::new();
        context
            .security_manager()
            .unwrap()
            .register_uri_scheme_as_secure("bonpland-notes");
        let lang = language();
        let lang = lang.split('.').next().unwrap();
        if lang == "C" || lang == "en_US" {
            context.set_spell_checking_languages(&["en_US"]);
        } else {
            context.set_spell_checking_languages(&[lang, "en_US"]);
        }
        context.set_spell_checking_enabled(true);
        let manager = web::UserContentManager::new();
        let settings = web::Settings::builder()
            .enable_media(false)
            .enable_webgl(false)
            .enable_webaudio(false)
            .enable_page_cache(false)
            .enable_dns_prefetching(false)
            .build();
        let view = web::WebView::builder()
            .web_context(&context)
            .network_session(&web::NetworkSession::new_ephemeral())
            .user_content_manager(&manager)
            .settings(&settings)
            .hexpand(true)
            .vexpand(true)
            .opacity(0.)
            .build();
        trace("webkit");
        policy(&view);

        let handle = gtk::WindowHandle::builder()
            .halign(gtk::Align::Start)
            .valign(gtk::Align::Start)
            .build();
        let overlay = gtk::Overlay::builder()
            .child(&view)
            .overflow(gtk::Overflow::Hidden)
            .build();
        overlay.add_overlay(&handle);
        let controls = [
            (gtk::PackType::Start, gtk::Align::Start),
            (gtk::PackType::End, gtk::Align::End),
        ]
        .map(|(side, align)| {
            let control = gtk::WindowControls::builder()
                .side(side)
                .valign(gtk::Align::Center)
                .build();
            let bar = gtk::Box::builder()
                .css_name("headerbar")
                .halign(align)
                .valign(gtk::Align::Start)
                .build();
            bar.append(&control);
            overlay.add_overlay(&bar);
            control
        });
        let style = gtk::CssProvider::new();
        style.load_from_data(STYLE);
        gtk::style_context_add_provider_for_display(
            &gdk::Display::default().unwrap(),
            &style,
            gtk::STYLE_PROVIDER_PRIORITY_USER + 1,
        );
        let window = gtk::ApplicationWindow::builder()
            .application(app)
            .title("Notes")
            .icon_name(ID)
            .child(&overlay)
            .titlebar(&gtk::Box::builder().visible(false).build())
            .width_request(480)
            .height_request(360)
            .build();
        window.add_css_class("notes");
        let this = Rc::new(Self {
            window,
            view,
            controls,
            handle,
            desktop: gio::Settings::new("org.gnome.desktop.interface"),
            worker,
            ready: Cell::new(false),
            waiting: RefCell::default(),
            closing: RefCell::default(),
            crashed: Cell::new(None),
            left: Cell::new(false),
            #[cfg(feature = "test-driver")]
            broken: Cell::new(false),
        });
        this.connect(app, &context, &manager);
        trace("load");
        this.view.load_uri(PAGE);
        this.paint(this.dark());
        let (place, zoom) = this
            .worker
            .wait(|store| Ok((store.get("window", V::Null)?, store.get("zoom", json!(1))?)))
            .unwrap_or((V::Null, json!(1)));
        this.window.set_default_size(
            place[0].as_i64().unwrap_or(1180) as i32,
            place[1].as_i64().unwrap_or(760) as i32,
        );
        if flag(&place[2]) {
            this.window.maximize();
        }
        this.zoom(zoom.as_f64().unwrap_or(1.));
        this.view.grab_focus();
        this
    }

    fn connect(
        self: &Rc<Self>,
        app: &gtk::Application,
        context: &web::WebContext,
        manager: &web::UserContentManager,
    ) {
        let weak = Rc::downgrade(self);
        context.register_uri_scheme("bonpland-notes", move |request| {
            if let Some(host) = weak.upgrade() {
                let request = request.clone();
                glib::spawn_future_local(async move {
                    if let Err(err) = host.serve(&request).await {
                        request.finish_error(&mut glib::Error::new(
                            gio::IOErrorEnum::NotFound,
                            &err.to_string(),
                        ));
                    }
                });
            }
        });
        let weak = Rc::downgrade(self);
        manager.connect_script_message_received(Some("notes"), move |_, value| {
            if let Some(host) = weak.upgrade() {
                if let Ok(request) = serde_json::from_str::<V>(&value.to_string()) {
                    glib::spawn_future_local(async move {
                        let result = host
                            .message(s(&request["name"]), request["args"].clone())
                            .await;
                        let ok = result.is_ok();
                        let response = result.unwrap_or_else(|e| json!(e.to_string()));
                        host.script(&format!("__notes.reply({},{ok},{response})", request["id"]));
                    });
                }
            }
        });
        manager.register_script_message_handler("notes", None);
        let weak = Rc::downgrade(self);
        self.view.connect_web_process_terminated(move |view, _| {
            if let Some(host) = weak.upgrade() {
                host.ready.set(false);
                if host
                    .crashed
                    .get()
                    .is_none_or(|t| t.elapsed() > Duration::from_secs(10))
                {
                    host.crashed.set(Some(Instant::now()));
                    view.load_uri(PAGE);
                }
            }
        });
        for controls in &self.controls {
            let weak = Rc::downgrade(self);
            controls.connect_empty_notify(move |_| {
                if let Some(host) = weak.upgrade() {
                    host.tell("insets", host.insets());
                }
            });
        }
        let weak = Rc::downgrade(self);
        self.desktop
            .connect_changed(Some("color-scheme"), move |_, _| {
                if let Some(host) = weak.upgrade() {
                    host.tell("dark", json!(host.dark()));
                }
            });
        let keys = gtk::EventControllerKey::new();
        keys.set_propagation_phase(gtk::PropagationPhase::Capture);
        let weak = Rc::downgrade(self);
        keys.connect_key_pressed(move |_, key, _, state| {
            if matches!(key, gdk::Key::Tab | gdk::Key::ISO_Left_Tab)
                && state.contains(gdk::ModifierType::CONTROL_MASK)
            {
                if let Some(host) = weak.upgrade() {
                    host.tell(
                        "cycle",
                        json!(if state.contains(gdk::ModifierType::SHIFT_MASK) {
                            -1
                        } else {
                            1
                        }),
                    );
                }
                return glib::Propagation::Stop;
            }
            glib::Propagation::Proceed
        });
        self.window.add_controller(keys);
        let weak = Rc::downgrade(self);
        self.window.connect_is_active_notify(move |w| {
            if let Some(host) = weak.upgrade().filter(|h| h.ready.get()) {
                host.tell(if w.is_active() { "focus" } else { "flush" }, V::Null);
            }
        });
        let weak = Rc::downgrade(self);
        app.connect_query_end(move |_| {
            if let Some(host) = weak.upgrade().filter(|h| h.ready.get()) {
                host.tell("flush", V::Null);
            }
        });
        let weak = Rc::downgrade(self);
        self.window.connect_close_request(move |_| {
            if let Some(host) = weak.upgrade() {
                if !host.ready.get() {
                    host.leave();
                } else if host.closing.borrow().is_none() {
                    let weak = Rc::downgrade(&host);
                    let timer = glib::timeout_add_seconds_local_once(5, move || {
                        if let Some(host) = weak.upgrade() {
                            host.closing.take();
                            host.leave();
                        }
                    });
                    host.closing.replace(Some(timer));
                    host.tell("close", V::Null);
                }
            }
            glib::Propagation::Stop
        });
        let weak = Rc::downgrade(self);
        glib::unix_signal_add_local(15, move || {
            if let Some(host) = weak.upgrade() {
                host.window.close();
                glib::ControlFlow::Continue
            } else {
                glib::ControlFlow::Break
            }
        });
    }
    fn dark(&self) -> bool {
        self.desktop.string("color-scheme") == "prefer-dark"
    }
    fn paint(&self, dark: bool) {
        let color = gdk::RGBA::parse(if dark { "#1f1f21" } else { "#ffffff" }).unwrap();
        self.view.set_background_color(&color);
        if dark {
            self.window.add_css_class("dark");
        } else {
            self.window.remove_css_class("dark");
        }
        let settings = gtk::Settings::default().unwrap();
        // Resolve GTK 4.20's enum at runtime; the same binary runs with GTK 4.6.
        let prop = "gtk-interface-color-scheme";
        if let Some(value) = settings
            .find_property(prop)
            .and_then(|ps| glib::EnumClass::with_type(ps.value_type()))
            .and_then(|class| class.to_value_by_nick(if dark { "dark" } else { "light" }))
        {
            settings.set_property_from_value(prop, &value);
        } else {
            settings.set_gtk_application_prefer_dark_theme(dark);
        }
    }
    fn zoom(&self, level: f64) {
        self.view.set_zoom_level(level);
        let height = (STRIP * level).round_ties_even() as i32;
        for c in &self.controls {
            c.parent().unwrap().set_size_request(-1, height);
        }
        self.handle.set_size_request(-1, height);
        self.tell("insets", self.insets());
    }
    pub fn insets(&self) -> V {
        let get = |c: &gtk::WindowControls| {
            if c.is_empty() {
                8
            } else {
                let width = c
                    .parent()
                    .unwrap()
                    .measure(gtk::Orientation::Horizontal, -1)
                    .1;
                (width as f64 / self.view.zoom_level()).round_ties_even() as i32 + 4
            }
        };
        json!({"left":get(&self.controls[0]),"right":get(&self.controls[1])})
    }
    fn leave(&self) {
        if self.left.replace(true) {
            return;
        }
        self.ready.set(false);
        let (w, h) = self.window.default_size();
        let place = json!([w, h, self.window.is_maximized()]);
        if let Err(e) = self.worker.wait(move |store| store.put("window", &place)) {
            eprintln!("{e}");
        }
        self.window.destroy();
    }
    fn stay(&self) {
        if let Some(timer) = self.closing.take() {
            timer.remove();
        }
    }
    fn tell(&self, kind: &str, value: V) {
        if self.ready.get() {
            self.script(&format!("__notes.event({},{value})", json!(kind)));
        } else {
            self.waiting.borrow_mut().push((kind.into(), value));
        }
    }
    fn script(&self, script: &str) {
        if !self.left.get() {
            self.view
                .evaluate_javascript(script, None, None, gio::Cancellable::NONE, |_| {});
        }
    }
    async fn serve(&self, request: &web::URISchemeRequest) -> Result<()> {
        let uri = request.uri().ok_or("Missing URI.")?;
        let (mime, path) = if uri == PAGE {
            trace("index");
            ("text/html".to_string(), here().join("index.html"))
        } else {
            let key = uri
                .strip_prefix("bonpland-notes://app/file/")
                .ok_or("This attachment is missing.")?;
            let small = key.ends_with("?small");
            let id = key.split('?').next().unwrap().to_owned();
            self.worker
                .ask(move |store| store.picture(&id, small))
                .await?
        };
        let size = path.metadata()?.len() as i64;
        let file = gio::File::for_path(path);
        request.finish(&file.read(gio::Cancellable::NONE)?, size, Some(&mime));
        Ok(())
    }
    async fn choose(&self, a: &V, save: bool) -> V {
        let chooser = gtk::FileChooserNative::builder()
            .transient_for(&self.window)
            .modal(true)
            .title(s(&a["title"]))
            .action(if save {
                gtk::FileChooserAction::Save
            } else {
                gtk::FileChooserAction::Open
            })
            .select_multiple(!save)
            .build();
        if save {
            chooser.set_current_name(s(&a["name"]));
        }
        let mut paths = vec![];
        if chooser.run_future().await == gtk::ResponseType::Accept {
            let files = chooser.files();
            for n in 0..files.n_items() {
                if let Some(path) = files
                    .item(n)
                    .and_then(|o| o.downcast::<gio::File>().ok())
                    .and_then(|f| f.path())
                {
                    paths.push(path);
                }
            }
        }
        chooser.destroy();
        if save {
            json!(paths.first())
        } else {
            json!(paths)
        }
    }

    async fn message(self: &Rc<Self>, name: &str, a: V) -> Result<V> {
        let level = self.view.zoom_level();
        match name {
            "start" => {
                self.ready.set(false);
                trace("start");
                let mut result = self
                    .worker
                    .ask(|store| store.call("start", &V::Null))
                    .await?;
                trace("db-read");
                result["language"] = json!(language());
                result["dark"] = json!(self.dark());
                result["insets"] = self.insets();
                return Ok(result);
            }
            "look" => {
                self.paint(flag(&a["dark"]));
                trace("look");
                self.view.set_opacity(1.);
                if !self.ready.replace(true) {
                    for (kind, value) in self.waiting.take() {
                        self.tell(&kind, value);
                    }
                }
            }
            "strip" => {
                let pixels = |n: f64| (n * level).round_ties_even() as i32;
                self.handle
                    .set_margin_start(pixels(a["x"].as_f64().unwrap_or_default()));
                self.handle.set_size_request(
                    pixels(a["width"].as_f64().unwrap_or_default()),
                    pixels(STRIP),
                );
            }
            "closed" => {
                self.stay();
                let host = self.clone();
                glib::idle_add_local_once(move || host.leave());
            }
            "stay" => self.stay(),
            "zoom" => {
                let by = a["by"].as_f64().unwrap_or_default();
                let zoom = if by == 0. {
                    1.
                } else {
                    ((level * 1.1_f64.powf(by) * 100.).round_ties_even() / 100.).clamp(0.5, 3.)
                };
                self.zoom(zoom);
                self.worker
                    .ask(move |store| store.put("zoom", &json!(zoom)))
                    .await?;
            }
            "open_link" => {
                let url = s(&a["url"]);
                let lower = url.to_ascii_lowercase();
                if !["http://", "https://", "mailto:", "tel:"]
                    .iter()
                    .any(|p| lower.starts_with(p))
                {
                    return Err("No application opens this.".into());
                }
                launch(url)?;
            }
            "open_attachment" => {
                let path = self
                    .worker
                    .ask(move |store| Ok(store.file(s(&a["identifier"]))?.1))
                    .await?;
                launch(&gio::File::for_path(path).uri())?;
            }
            "licences" => self.tell(
                "open",
                json!([
                    here().join("LICENSE"),
                    here().join("THIRD_PARTY_LICENSES.txt")
                ]),
            ),
            "copy" => self.window.clipboard().set_text(s(&a["text"])),
            "clipboard_image" => {
                if let Ok(Some(texture)) = self.window.clipboard().read_texture_future().await {
                    let bytes = texture.save_to_png_bytes();
                    return self.worker.ask(move|store|store.call("attach",&json!({"name":"image.png","data":glib::base64_encode(&bytes).as_str()}))).await;
                }
            }
            "choose_open" | "choose_save" => {
                return Ok(self.choose(&a, name == "choose_save").await)
            }
            #[cfg(feature = "test-driver")]
            "save" if self.broken.get() => return Err("disk full".into()),
            _ => {
                let name = name.to_owned();
                return self.worker.ask(move |store| store.call(&name, &a)).await;
            }
        }
        Ok(V::Null)
    }
}

fn launch(uri: &str) -> Result<()> {
    gio::AppInfo::launch_default_for_uri(
        uri,
        Some(&gdk::Display::default().unwrap().app_launch_context()),
    )
    .map_err(|_| "No application opens this.")?;
    Ok(())
}
pub fn run() -> glib::ExitCode {
    trace("run");
    glib::set_prgname(Some(ID));
    glib::set_application_name("Notes");
    let app = gtk::Application::builder()
        .application_id(ID)
        .flags(gio::ApplicationFlags::HANDLES_COMMAND_LINE)
        .build();
    let state = Rc::new(RefCell::new(None::<Rc<Notes>>));
    let active = state.clone();
    app.connect_activate(move |app| {
        if active.borrow().as_ref().is_none_or(|n| n.left.get()) {
            let host = Notes::build(app);
            #[cfg(feature = "test-driver")]
            if std::env::var_os("BONPLAND_INSIDE").is_some() {
                crate::driver::inside(host.clone());
            }
            active.replace(Some(host));
        }
        active.borrow().as_ref().unwrap().window.present();
    });
    app.connect_command_line(move |app, line| {
        app.activate();
        let args = line.arguments();
        let host = state.borrow();
        let host = host.as_ref().unwrap();
        let paths = args
            .iter()
            .skip(1)
            .filter(|p| *p != "--new")
            .filter_map(|arg| line.create_file_for_arg(arg).path())
            .collect::<Vec<_>>();
        if !paths.is_empty() {
            host.tell("open", json!(paths));
        }
        if args.iter().any(|p| p == "--new") {
            host.tell("command", json!("new-tab"));
        }
        glib::ExitCode::SUCCESS
    });
    app.run()
}
