//! Liquid Glass and the look of the icons, in the Appearance page of Settings.
//! Settings takes no plugins, but GIO loads modules from GIO_EXTRA_MODULES, which only our launcher sets. This one waits for the page and adds
//! its groups to it with the public functions of GTK and libadwaita. If anything is not as expected, the page stays as it is.
use gtk::{
    cairo, gdk, gio,
    glib::{
        self,
        translate::{FromGlib, IntoGlib},
    },
    prelude::*,
};
use std::{
    f64::consts::PI,
    ffi::{c_char, c_uint, c_void},
    ptr,
    sync::Once,
};

const ID: &str = "org.gnome.shell.extensions.bonpland";
const LOOKS: [&str; 4] = ["default", "dark", "clear", "tinted"];
const STYLES: [&str; 2] = ["clear", "tinted"];
const TINTS: [(&str, &str); 10] = [
    ("accent", "@accent_bg_color"),
    ("blue", "#007aff"),
    ("teal", "#30b0c7"),
    ("green", "#34c759"),
    ("yellow", "#ffcc00"),
    ("orange", "#ff9500"),
    ("red", "#ff3b30"),
    ("pink", "#ff2d55"),
    ("purple", "#af52de"),
    ("slate", "#738094"),
];

// Settings is linked with libadwaita. Where it lacked one of these, the module would not load and nothing else would change.
extern "C" {
    fn adw_action_row_add_suffix(row: *mut c_void, widget: *mut gtk::ffi::GtkWidget);
    fn adw_action_row_get_type() -> glib::ffi::GType;
    fn adw_combo_row_get_type() -> glib::ffi::GType;
    fn adw_preferences_group_add(group: *mut c_void, widget: *mut gtk::ffi::GtkWidget);
    fn adw_preferences_group_get_type() -> glib::ffi::GType;
    fn adw_preferences_page_add(page: *mut c_void, group: *mut c_void);
    fn adw_preferences_page_get_type() -> glib::ffi::GType;
    fn adw_switch_row_get_type() -> glib::ffi::GType;
}

#[link(name = "gmodule-2.0")]
extern "C" {
    fn g_module_make_resident(module: *mut c_void);
}

struct Words {
    glass: &'static str,
    about: &'static str,
    style: &'static str,
    styles: [&'static str; 2],
    blur: &'static str,
    icons: &'static str,
    looks: [&'static str; 4],
    tint: &'static str,
    tints: [&'static str; 10], // in the order of TINTS
}

fn words() -> Words {
    let language = glib::language_names()
        .first()
        .map(|name| name.to_string())
        .unwrap_or_default();
    match language.get(..2) {
        Some("es") => Words {
            glass: "Liquid Glass",
            about: "El Dock, los menús y los widgets dejan ver lo que hay detrás",
            style: "Aspecto",
            styles: ["Transparente", "Tintado"],
            blur: "Desenfoque",
            icons: "Iconos y widgets",
            looks: ["Por defecto", "Oscuro", "Transparente", "Tintado"],
            tint: "Color de los iconos",
            tints: [
                "Color de acento",
                "Azul",
                "Verde azulado",
                "Verde",
                "Amarillo",
                "Naranja",
                "Rojo",
                "Rosa",
                "Morado",
                "Gris pizarra",
            ],
        },
        Some("zh") => Words {
            glass: "液态玻璃",
            about: "程序坞、菜单和小组件会透出后面的内容",
            style: "外观",
            styles: ["透明", "色调"],
            blur: "模糊",
            icons: "图标与小组件",
            looks: ["默认", "深色", "透明", "色调"],
            tint: "图标颜色",
            tints: [
                "强调色",
                "蓝色",
                "青色",
                "绿色",
                "黄色",
                "橙色",
                "红色",
                "粉色",
                "紫色",
                "石板灰",
            ],
        },
        _ => Words {
            glass: "Liquid Glass",
            about: "The Dock, the menus and the widgets show what is behind them",
            style: "Look",
            styles: ["Clear", "Tinted"],
            blur: "Blur",
            icons: "Icons and Widgets",
            looks: ["Default", "Dark", "Clear", "Tinted"],
            tint: "Icon Color",
            tints: [
                "Accent color",
                "Blue",
                "Teal",
                "Green",
                "Yellow",
                "Orange",
                "Red",
                "Pink",
                "Purple",
                "Slate",
            ],
        },
    }
}

/// A widget of libadwaita, by its type.
fn new(kind: glib::ffi::GType) -> gtk::Widget {
    // SAFETY: the types come from libadwaita, and all of them are widgets.
    let kind = unsafe { glib::Type::from_glib(kind) };
    glib::Object::with_type(kind)
        .downcast()
        .expect("a widget of libadwaita")
}

fn group(title: &str) -> gtk::Widget {
    // SAFETY: it only registers the type.
    let group = new(unsafe { adw_preferences_group_get_type() });
    group.set_property("title", title);
    group
}

fn add(group: &gtk::Widget, row: &impl IsA<gtk::Widget>) {
    // SAFETY: both are live widgets, and the first one is a group.
    unsafe { adw_preferences_group_add(group.as_ptr().cast(), row.as_ref().as_ptr()) }
}

fn suffix(row: &gtk::Widget, widget: &impl IsA<gtk::Widget>) {
    // SAFETY: both are live widgets, and the first one is an action row.
    unsafe { adw_action_row_add_suffix(row.as_ptr().cast(), widget.as_ref().as_ptr()) }
}

fn find(widget: &gtk::Widget, wanted: &dyn Fn(&gtk::Widget) -> bool) -> Option<gtk::Widget> {
    if wanted(widget) {
        return Some(widget.clone());
    }
    let mut child = widget.first_child();
    while let Some(widget) = child {
        if let Some(found) = find(&widget, wanted) {
            return Some(found);
        }
        child = widget.next_sibling();
    }
    None
}

fn is_page(widget: &gtk::Widget) -> bool {
    widget.type_().name() == "CcBackgroundPanel"
}

fn settings() -> Option<gio::Settings> {
    let folder = glib::user_data_dir().join("gnome-shell/extensions/bonpland@eyverop/schemas");
    let source = gio::SettingsSchemaSource::from_directory(
        folder,
        gio::SettingsSchemaSource::default().as_ref(),
        true,
    )
    .ok()?;
    let schema = source.lookup(ID, false)?;
    Some(gio::Settings::new_full(
        &schema,
        None::<&gio::SettingsBackend>,
        None,
    ))
}

/// Buttons of which one is down, the one of the setting.
fn choice(
    settings: &gio::Settings,
    key: &'static str,
    buttons: Vec<(&'static str, gtk::ToggleButton)>,
) {
    let first = buttons[0].1.clone();
    for (n, (name, button)) in buttons.into_iter().enumerate() {
        if n > 0 {
            button.set_group(Some(&first));
        }
        settings
            .bind(key, &button, "active")
            .mapping(move |value, _| Some((value.str() == Some(name)).to_value()))
            // Only the one that goes down writes.
            .set_mapping(move |value, _| {
                value
                    .get::<bool>()
                    .is_ok_and(|down| down)
                    .then(|| name.to_variant())
            })
            .build();
    }
}

fn rounded(cr: &cairo::Context, x: f64, y: f64, width: f64, height: f64, r: f64) {
    cr.new_sub_path();
    cr.arc(x + width - r, y + r, r, -PI / 2.0, 0.0);
    cr.arc(x + width - r, y + height - r, r, 0.0, PI / 2.0);
    cr.arc(x + r, y + height - r, r, PI / 2.0, PI);
    cr.arc(x + r, y + r, r, PI, PI * 1.5);
    cr.close_path();
}

fn fall(from: (f64, f64, f64, f64), to: (f64, f64, f64, f64), end: f64) -> cairo::LinearGradient {
    let paint = cairo::LinearGradient::new(0.0, 0.0, 0.0, end);
    paint.add_color_stop_rgba(0.0, from.0, from.1, from.2, from.3);
    paint.add_color_stop_rgba(1.0, to.0, to.1, to.2, to.3);
    paint
}

/// An icon with each look, over a sky at dusk.
fn sample(cr: &cairo::Context, look: usize, width: f64, height: f64) -> Result<(), cairo::Error> {
    let size = 44.0;
    rounded(cr, 0.0, 0.0, width, height, 11.0);
    cr.clip();
    cr.set_source(fall(
        (0.36, 0.45, 0.72, 1.0),
        (0.95, 0.62, 0.45, 1.0),
        height,
    ))?;
    cr.paint()?;
    cr.translate((width - size) / 2.0, (height - size) / 2.0);
    let night = ((0.2, 0.2, 0.22, 1.0), (0.08, 0.08, 0.09, 1.0));
    let blue = (0.04, 0.52, 1.0);
    let (tile, ink) = match look {
        0 => (
            ((0.25, 0.68, 1.0, 1.0), (0.0, 0.42, 0.95, 1.0)),
            (1.0, 1.0, 1.0),
        ),
        1 => (night, blue),
        2 => (
            ((1.0, 1.0, 1.0, 0.38), (1.0, 1.0, 1.0, 0.2)),
            (1.0, 1.0, 1.0),
        ),
        _ => (
            ((0.78, 0.86, 1.0, 1.0), (0.62, 0.76, 1.0, 1.0)),
            (0.0, 0.36, 0.86),
        ),
    };
    rounded(cr, 0.0, 0.0, size, size, 10.5);
    cr.set_source(fall(tile.0, tile.1, size))?;
    cr.fill_preserve()?;
    cr.set_line_width(1.0);
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.35);
    cr.stroke()?;
    cr.set_source_rgb(ink.0, ink.1, ink.2);
    for (x, y, r) in [(16.0, 25.0, 6.5), (23.5, 20.5, 8.5), (30.0, 26.0, 5.5)] {
        cr.arc(x, y, r, 0.0, PI * 2.0);
        cr.fill()?;
    }
    rounded(cr, 12.0, 23.0, 22.0, 8.5, 4.0);
    cr.fill()
}

fn style() {
    let mut css = String::from(
        "button.bonpland-look { padding: 3px; min-height: 0; min-width: 0; border: none; border-radius: 14px; background: none; box-shadow: none; }
        button.bonpland-look:hover { background: alpha(currentColor, 0.1); }
        button.bonpland-look:checked { background: @accent_bg_color; }
        button.bonpland-tint { padding: 0; min-height: 20px; min-width: 20px; border: none; border-radius: 99px; box-shadow: inset 0 0 0 1px alpha(black, 0.12); }
        button.bonpland-tint:checked { box-shadow: inset 0 0 0 1px alpha(black, 0.12), 0 0 0 2px @card_bg_color, 0 0 0 4px alpha(currentColor, 0.55); }
        button.bonpland-look:focus-visible, button.bonpland-tint:focus-visible { outline: 2px solid alpha(@accent_bg_color, 0.6); outline-offset: 3px; }",
    );
    for (name, colour) in TINTS {
        css += &format!("\nbutton.bonpland-tint.{name} {{ background: {colour}; }}");
    }
    let provider = gtk::CssProvider::new();
    provider.load_from_data(&css);
    if let Some(display) = gdk::Display::default() {
        // Over the style of the user, which is the one of bonpland for every button.
        gtk::style_context_add_provider_for_display(
            &display,
            &provider,
            gtk::STYLE_PROVIDER_PRIORITY_USER + 1,
        );
    }
}

fn glass(settings: &gio::Settings, words: &Words) -> gtk::Widget {
    let group = group(words.glass);
    // SAFETY: they only register the types.
    let (switch, look, blur) = unsafe {
        (
            new(adw_switch_row_get_type()),
            new(adw_combo_row_get_type()),
            new(adw_action_row_get_type()),
        )
    };
    switch.set_property("title", words.glass);
    switch.set_property("subtitle", words.about);
    settings.bind("liquid-glass", &switch, "active").build();

    look.set_property("title", words.style);
    look.set_property("model", gtk::StringList::new(&words.styles));
    settings
        .bind("glass-style", &look, "selected")
        .mapping(|value, _| {
            let at = STYLES.iter().position(|name| value.str() == Some(name))?;
            Some((at as u32).to_value())
        })
        .set_mapping(|value, _| {
            let at = value.get::<u32>().ok()? as usize;
            Some(STYLES.get(at)?.to_variant())
        })
        .build();

    blur.set_property("title", words.blur);
    let scale = gtk::Scale::with_range(gtk::Orientation::Horizontal, 0.0, 100.0, 5.0);
    scale.set_width_request(220);
    scale.set_valign(gtk::Align::Center);
    scale.update_property(&[gtk::accessible::Property::Label(words.blur)]);
    settings
        .bind("glass-blur", &scale.adjustment(), "value")
        .build();
    suffix(&blur, &scale);

    for row in [&look, &blur] {
        switch
            .bind_property("active", row, "sensitive")
            .sync_create()
            .build();
    }
    for row in [&switch, &look, &blur] {
        add(&group, row);
    }
    group
}

fn icons(settings: &gio::Settings, words: &Words) -> gtk::Widget {
    let group = group(words.icons);
    let line = gtk::Box::builder()
        .homogeneous(true)
        .spacing(12)
        .margin_top(14)
        .margin_bottom(12)
        .margin_start(12)
        .margin_end(12)
        .build();
    let mut buttons = Vec::new();
    for (at, look) in LOOKS.into_iter().enumerate() {
        let picture = gtk::DrawingArea::builder()
            .content_width(84)
            .content_height(64)
            .build();
        picture.set_draw_func(move |_, cr, width, height| {
            let _ = sample(cr, at, f64::from(width), f64::from(height));
        });
        let button = gtk::ToggleButton::builder()
            .child(&picture)
            .css_classes(["bonpland-look"])
            .halign(gtk::Align::Center)
            .build();
        button.update_property(&[gtk::accessible::Property::Label(words.looks[at])]);
        let label = gtk::Label::new(Some(words.looks[at]));
        let column = gtk::Box::new(gtk::Orientation::Vertical, 6);
        column.append(&button);
        column.append(&label);
        line.append(&column);
        buttons.push((look, button));
    }
    choice(settings, "icon-style", buttons);
    let card = gtk::ListBoxRow::builder()
        .child(&line)
        .activatable(false)
        .focusable(false)
        .build();
    add(&group, &card);

    // SAFETY: it only registers the type.
    let row = new(unsafe { adw_action_row_get_type() });
    row.set_property("title", words.tint);
    let line = gtk::Box::builder()
        .spacing(9)
        .valign(gtk::Align::Center)
        .build();
    let mut buttons = Vec::new();
    for ((name, _), label) in TINTS.into_iter().zip(words.tints) {
        let button = gtk::ToggleButton::builder()
            .css_classes(["bonpland-tint", name])
            .valign(gtk::Align::Center)
            .build();
        button.set_tooltip_text(Some(label));
        button.update_property(&[gtk::accessible::Property::Label(label)]);
        line.append(&button);
        buttons.push((name, button));
    }
    choice(settings, "icon-tint", buttons);
    suffix(&row, &line);
    settings
        .bind("icon-style", &row, "visible")
        .mapping(|value, _| Some((value.str() == Some("tinted")).to_value()))
        .get_only()
        .build();
    add(&group, &row);
    group
}

fn furnish(panel: &gtk::Widget) {
    const NAME: &str = "bonpland-glass";
    // SAFETY: it only registers the type.
    let kind: glib::Type = unsafe { glib::Type::from_glib(adw_preferences_page_get_type()) };
    let Some(page) = find(panel, &|widget| widget.type_().is_a(kind)) else {
        return;
    };
    if find(&page, &|widget| widget.widget_name() == NAME).is_some() {
        return;
    }
    let Some(settings) = settings() else {
        return;
    };
    static STYLE: Once = Once::new();
    STYLE.call_once(style);
    let words = words();
    let groups = [glass(&settings, &words), icons(&settings, &words)];
    groups[0].set_widget_name(NAME);
    for group in &groups {
        // SAFETY: a live page takes a live group.
        unsafe { adw_preferences_page_add(page.as_ptr().cast(), group.as_ptr().cast()) };
    }
    // They go before the wallpapers, which are many. Without the usual box they stay at the end.
    let Some(list) = groups[0].parent().and_downcast::<gtk::Box>() else {
        return;
    };
    let mut before = groups[0]
        .prev_sibling()
        .and_then(|last| last.prev_sibling());
    if before.is_some() {
        for group in &groups {
            list.reorder_child_after(group, before.as_ref());
            before = Some(group.clone());
        }
    }
}

unsafe extern "C" fn mapped(
    _: *mut glib::gobject_ffi::GSignalInvocationHint,
    _: c_uint,
    values: *const glib::gobject_ffi::GValue,
    _: glib::ffi::gpointer,
) -> glib::ffi::gboolean {
    // SAFETY: the first value of a signal is the widget that emits it.
    let widget = unsafe { &*values.cast::<glib::Value>() }.get::<gtk::Widget>();
    if let Ok(widget) = widget {
        if is_page(&widget) {
            // Not while GTK is showing it.
            glib::idle_add_local_once(move || furnish(&widget));
        }
    }
    glib::ffi::GTRUE
}

fn start() {
    // SAFETY: this runs in the main loop of Settings, after GTK has started.
    unsafe {
        if gtk::ffi::gtk_is_initialized() == 0 {
            return;
        }
        gtk::set_initialized();
        let signal = glib::gobject_ffi::g_signal_lookup(
            c"map".as_ptr(),
            gtk::Widget::static_type().into_glib(),
        );
        if signal != 0 {
            glib::gobject_ffi::g_signal_add_emission_hook(
                signal,
                0,
                Some(mapped),
                ptr::null_mut(),
                None,
            );
        }
    }
    // With "Change Background…" the page is already there.
    for window in gtk::Window::list_toplevels() {
        if let Some(panel) = find(&window, &is_page) {
            furnish(&panel);
        }
    }
}

// GIO closes its modules after asking them what they have, and GTK keeps our functions.
#[no_mangle]
extern "C" fn g_module_check_init(module: *mut c_void) -> *const c_char {
    // SAFETY: GModule supplies its own open handle to this hook.
    unsafe { g_module_make_resident(module) };
    ptr::null()
}

#[no_mangle]
extern "C" fn g_io_module_load(_: *mut c_void) {
    static START: Once = Once::new();
    START.call_once(|| {
        glib::idle_add_once(start);
    });
}

#[no_mangle]
extern "C" fn g_io_module_unload(_: *mut c_void) {}
