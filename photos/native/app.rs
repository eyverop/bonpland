//! GTK owns the frame and WebKit draws the page, as in Notes. The picture lives in the worker.
use gtk::{gdk, gio, prelude::*};
use photos::{
    brain::{self, Task},
    editor::Editor,
    file::{path_from, path_to},
    Result,
};
use serde_json::{json, Value as V};
use std::{
    cell::{Cell, RefCell},
    collections::HashMap,
    path::PathBuf,
    rc::Rc,
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc, Arc, Mutex,
    },
    time::Duration,
};
use webkit6::{self as web, prelude::*};

const ID: &str = "top.eyver.bonpland.Photos";
const PAGE: &str = "bonpland-photos://app/";
const STRIP: i32 = 52;
const STYLE: &str = include_str!("window.css");

fn folder() -> PathBuf {
    glib::user_data_dir().join("bonpland-photos")
}
fn s(value: &V) -> &str {
    value.as_str().unwrap_or_default()
}

type Work = Box<dyn FnOnce(&mut Editor) + Send>;
struct Worker(mpsc::Sender<Work>);
impl Worker {
    fn new() -> Self {
        let (tx, rx) = mpsc::channel::<Work>();
        std::thread::spawn(move || {
            let mut editor = Editor::new(&folder());
            for work in rx {
                work(&mut editor);
            }
        });
        Self(tx)
    }
    async fn ask(&self, name: String, a: V) -> Result<(V, Option<Vec<u8>>)> {
        let (tx, rx) = futures_channel::oneshot::channel();
        let work: Work = Box::new(move |editor| {
            let _ = tx.send(editor.call(&name, &a));
        });
        self.0.send(work).map_err(|_| "The editor stopped.")?;
        rx.await?
    }
}

pub struct Photos {
    pub window: gtk::ApplicationWindow,
    pub view: web::WebView,
    pub ready: Cell<bool>,
    controls: [gtk::WindowControls; 2],
    handle: gtk::WindowHandle,
    desktop: gio::Settings,
    worker: Worker,
    /// Stops the download.
    cancel: Arc<AtomicBool>,
    /// Pixels that the page is about to ask for.
    frames: RefCell<HashMap<u64, Vec<u8>>>,
    waiting: RefCell<Vec<(String, V)>>,
    closing: RefCell<Option<glib::SourceId>>,
    left: Cell<bool>,
}

fn policy(view: &web::WebView) {
    view.connect_decide_policy(|_, decision, kind| {
        let page = kind == web::PolicyDecisionType::NavigationAction
            && decision
                .downcast_ref::<web::NavigationPolicyDecision>()
                .and_then(|d| d.navigation_action())
                .and_then(|mut a| a.request())
                .and_then(|r| r.uri())
                .as_deref()
                == Some(PAGE);
        if page || kind == web::PolicyDecisionType::Response {
            return false;
        }
        decision.ignore();
        true
    });
    view.connect_context_menu(|_, _, _| true);
}

impl Photos {
    fn build(app: &gtk::Application) -> Rc<Self> {
        let context = web::WebContext::new();
        let security = context.security_manager().unwrap();
        security.register_uri_scheme_as_secure("bonpland-photos");
        security.register_uri_scheme_as_cors_enabled("bonpland-photos");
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
        policy(&view);

        let handle = gtk::WindowHandle::builder()
            .halign(gtk::Align::Start)
            .valign(gtk::Align::Start)
            .height_request(STRIP)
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
                .height_request(STRIP)
                .build();
            bar.append(&control);
            overlay.add_overlay(&bar);
            control
        });
        let window = gtk::ApplicationWindow::builder()
            .application(app)
            .title("Photos")
            .icon_name(ID)
            .child(&overlay)
            .titlebar(&gtk::Box::builder().visible(false).build())
            .default_width(1240)
            .default_height(800)
            .width_request(720)
            .height_request(480)
            .build();
        window.add_css_class("photos");
        let this = Rc::new(Self {
            window,
            view,
            controls,
            handle,
            desktop: gio::Settings::new("org.gnome.desktop.interface"),
            worker: Worker::new(),
            cancel: Arc::default(),
            frames: RefCell::default(),
            ready: Cell::new(false),
            waiting: RefCell::default(),
            closing: RefCell::default(),
            left: Cell::new(false),
        });
        this.connect(&context, &manager);
        this.view.load_uri(PAGE);
        this.paint(this.dark());
        let place = std::fs::read(folder().join("window.json")).unwrap_or_default();
        let place: V = serde_json::from_slice(&place).unwrap_or_default();
        if let (Some(w), Some(h)) = (place[0].as_i64(), place[1].as_i64()) {
            this.window.set_default_size(w as i32, h as i32);
        }
        if place[2] == true {
            this.window.maximize();
        }
        this.view.grab_focus();
        this
    }

    fn connect(self: &Rc<Self>, context: &web::WebContext, manager: &web::UserContentManager) {
        let weak = Rc::downgrade(self);
        context.register_uri_scheme("bonpland-photos", move |request| {
            let Some(host) = weak.upgrade() else { return };
            if let Err(e) = host.serve(request) {
                let e = glib::Error::new(gio::IOErrorEnum::NotFound, &e.to_string());
                request.finish_error(&mut e.clone());
            }
        });
        let weak = Rc::downgrade(self);
        manager.connect_script_message_received(Some("photos"), move |_, value| {
            let Some(host) = weak.upgrade() else { return };
            let Ok(request) = serde_json::from_str::<V>(&value.to_string()) else {
                return;
            };
            glib::spawn_future_local(async move {
                let answer = host
                    .message(s(&request["name"]), request["args"].clone())
                    .await;
                let ok = answer.is_ok();
                let answer = answer.unwrap_or_else(|e| json!(e.to_string()));
                host.script(&format!("__photos.reply({},{ok},{answer})", request["id"]));
            });
        });
        manager.register_script_message_handler("photos", None);
        let weak = Rc::downgrade(self);
        self.view.connect_web_process_terminated(move |view, _| {
            if let Some(host) = weak.upgrade() {
                // The file is as it was. Reload once the page had been working, and not in circles.
                if host.ready.replace(false) {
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
        let weak = Rc::downgrade(self);
        self.window.connect_close_request(move |_| {
            if let Some(host) = weak.upgrade() {
                if !host.ready.get() {
                    host.leave();
                } else if host.closing.borrow().is_none() {
                    // A page that does not answer does not keep the window open.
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
    }
    fn dark(&self) -> bool {
        self.desktop.string("color-scheme") == "prefer-dark"
    }
    fn paint(&self, dark: bool) {
        let color = gdk::RGBA::parse(if dark { "#1e1e1e" } else { "#ffffff" }).unwrap();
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
    pub fn insets(&self) -> V {
        let get = |c: &gtk::WindowControls| {
            if c.is_empty() {
                return 8;
            }
            let bar = c.parent().unwrap();
            bar.measure(gtk::Orientation::Horizontal, -1).1 + 4
        };
        json!({"left": get(&self.controls[0]), "right": get(&self.controls[1])})
    }
    fn leave(&self) {
        if self.left.replace(true) {
            return;
        }
        self.ready.set(false);
        self.cancel.store(true, Ordering::Relaxed);
        let (w, h) = self.window.default_size();
        let place = json!([w, h, self.window.is_maximized()]).to_string();
        let _ = std::fs::create_dir_all(folder());
        let _ = std::fs::write(folder().join("window.json"), place);
        self.window.destroy();
    }
    fn stay(&self) {
        if let Some(timer) = self.closing.take() {
            timer.remove();
        }
    }
    pub fn tell(&self, kind: &str, value: V) {
        if self.ready.get() {
            self.script(&format!("__photos.event({},{value})", json!(kind)));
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
    fn serve(&self, request: &web::URISchemeRequest) -> Result<()> {
        let uri = request.uri().ok_or("Missing URI.")?;
        let (mime, bytes) = if uri == PAGE {
            let here = std::env::current_exe()?.with_file_name("index.html");
            ("text/html", std::fs::read(here)?)
        } else {
            let id = uri.rsplit('/').next().unwrap_or_default().parse()?;
            let frame = self.frames.borrow_mut().remove(&id);
            ("application/octet-stream", frame.ok_or("No such frame.")?)
        };
        let size = bytes.len() as i64;
        let stream = gio::MemoryInputStream::from_bytes(&glib::Bytes::from_owned(bytes));
        request.finish(&stream, size, Some(mime));
        Ok(())
    }
    /// Apart from the worker: the picture can still be edited.
    async fn fetch(self: &Rc<Self>, task: Task) -> Result<V> {
        self.cancel.store(false, Ordering::Relaxed);
        let (tx, rx) = futures_channel::oneshot::channel();
        let (cancel, at) = (self.cancel.clone(), Arc::new(Mutex::new((0, 0))));
        let told = at.clone();
        std::thread::spawn(move || {
            let progress = |done, all| *told.lock().unwrap() = (done, all);
            let _ = tx.send(brain::fetch(
                &folder().join("models"),
                task,
                &progress,
                &cancel,
            ));
        });
        let host = self.clone();
        let timer = glib::timeout_add_local(Duration::from_millis(200), move || {
            let (done, all) = *at.lock().unwrap();
            if all > 0 {
                host.tell("progress", json!({"done": done, "all": all}));
            }
            glib::ControlFlow::Continue
        });
        let answer = rx.await;
        timer.remove();
        answer??;
        Ok(V::Null)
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
            .build();
        if save {
            chooser.set_current_name(s(&a["name"]));
            let folder = path_from(&a["path"]).parent().map(gio::File::for_path);
            let _ = chooser.set_current_folder(folder.as_ref());
        } else {
            let pictures = gtk::FileFilter::new();
            pictures.add_mime_type("image/*");
            chooser.set_filter(&pictures);
        }
        let mut path = None;
        if chooser.run_future().await == gtk::ResponseType::Accept {
            path = chooser.file().and_then(|f| f.path());
        }
        chooser.destroy();
        path.map_or(V::Null, |p| path_to(&p))
    }
    async fn message(self: &Rc<Self>, name: &str, a: V) -> Result<V> {
        match name {
            "start" => {
                self.ready.set(false);
                let language = glib::language_names();
                let language = language.first().map_or("en", |l| l.as_str());
                return Ok(
                    json!({"language": language, "dark": self.dark(), "insets": self.insets()}),
                );
            }
            "look" => {
                self.paint(a["dark"] == true);
                self.view.set_opacity(1.);
                if !self.ready.replace(true) {
                    for (kind, value) in self.waiting.take() {
                        self.tell(&kind, value);
                    }
                }
            }
            // The part of the top without buttons moves the window.
            "strip" => {
                let pixels = |v: &V| v.as_f64().unwrap_or_default().round() as i32;
                self.handle.set_margin_start(pixels(&a["x"]));
                self.handle.set_size_request(pixels(&a["width"]), STRIP);
            }
            "closed" => {
                self.stay();
                let host = self.clone();
                glib::idle_add_local_once(move || host.leave());
            }
            "stay" => self.stay(),
            "fetch" => {
                let task = Task::named(s(&a["task"])).ok_or("Unknown task.")?;
                return self.fetch(task).await;
            }
            "cancel" => self.cancel.store(true, Ordering::Relaxed),
            "choose_open" | "choose_save" => {
                return Ok(self.choose(&a, name == "choose_save").await)
            }
            _ => {
                let (mut answer, pixels) = self.worker.ask(name.into(), a).await?;
                if let Some(pixels) = pixels {
                    thread_local!(static NEXT: Cell<u64> = const { Cell::new(0) });
                    let id = NEXT.replace(NEXT.get() + 1);
                    let mut frames = self.frames.borrow_mut();
                    // The page asks for them at once: old ones were left by a page that is gone.
                    frames.retain(|old, _| old + 8 > id);
                    frames.insert(id, pixels);
                    answer["frame"] = json!(id);
                }
                if name == "open" || name == "save" {
                    self.window.set_title(answer["name"].as_str());
                }
                return Ok(answer);
            }
        }
        Ok(V::Null)
    }
}

pub fn run() -> glib::ExitCode {
    glib::set_prgname(Some(ID));
    glib::set_application_name("Photos");
    let app = gtk::Application::builder()
        .application_id(ID)
        .flags(gio::ApplicationFlags::HANDLES_COMMAND_LINE)
        .build();
    app.connect_startup(|_| {
        let style = gtk::CssProvider::new();
        style.load_from_data(STYLE);
        gtk::style_context_add_provider_for_display(
            &gdk::Display::default().unwrap(),
            &style,
            gtk::STYLE_PROVIDER_PRIORITY_USER + 1,
        );
    });
    let hosts = Rc::new(RefCell::new(Vec::<Rc<Photos>>::new()));
    app.connect_command_line(move |app, line| {
        hosts.borrow_mut().retain(|h| !h.left.get());
        let arguments = line.arguments();
        let mut paths: Vec<_> = arguments
            .iter()
            .skip(1)
            .map(|arg| line.create_file_for_arg(arg).path())
            .collect();
        if paths.is_empty() {
            paths.push(None);
        }
        // One window for each picture.
        for path in paths {
            let host = Photos::build(app);
            #[cfg(feature = "test-driver")]
            if std::env::var_os("BONPLAND_INSIDE").is_some() {
                crate::driver::inside(host.clone());
            }
            if let Some(path) = path {
                host.tell("open", path_to(&path));
            }
            host.window.present();
            hosts.borrow_mut().push(host);
        }
        glib::ExitCode::SUCCESS
    });
    app.run()
}
