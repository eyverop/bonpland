//! Nautilus loads the module system-wide. Attach controllers only for users who opted in.
use gtk::{gio, glib, prelude::*};
use std::{
    ffi::{c_char, c_int, c_void},
    ptr,
    sync::Once,
};

fn opened(windows: &gio::ListModel, at: u32, _: u32, added: u32) {
    for n in at..at + added {
        let Some(window) = windows.item(n).and_downcast::<gtk::Window>() else {
            continue;
        };
        let click = gtk::GestureClick::builder()
            .button(2)
            .propagation_phase(gtk::PropagationPhase::Capture)
            .build();
        click.connect_pressed(|click, _, x, y| {
            // Leave tabs and the sidebar alone.
            if click
                .widget()
                .and_then(|w| w.pick(x, y, gtk::PickFlags::DEFAULT))
                .and_then(|w| w.ancestor(gtk::ListBase::static_type()))
                .is_some()
            {
                click.set_state(gtk::EventSequenceState::Claimed);
            }
        });
        window.add_controller(click);
    }
}

#[link(name = "gmodule-2.0")]
extern "C" {
    fn g_module_make_resident(module: *mut c_void);
}

// Older Nautilus versions close modules without registered types. GTK still owns our callbacks.
#[no_mangle]
extern "C" fn g_module_check_init(module: *mut c_void) -> *const c_char {
    // SAFETY: GModule supplies its own open handle to this hook.
    unsafe { g_module_make_resident(module) };
    ptr::null()
}

#[no_mangle]
extern "C" fn nautilus_module_initialize(_: *mut c_void) {
    static START: Once = Once::new();
    if glib::home_dir()
        .join(".local/share/bonpland/files-enabled")
        .is_file()
    {
        START.call_once(|| {
            glib::idle_add_local_once(|| {
                // SAFETY: this runs on Nautilus' GTK main context after startup.
                unsafe {
                    if gtk::ffi::gtk_is_initialized() == 0 {
                        return;
                    }
                    gtk::set_initialized();
                }
                let windows = gtk::Window::toplevels();
                windows.connect_items_changed(opened);
                opened(&windows, 0, 0, windows.n_items());
            });
        });
    }
}

#[no_mangle]
extern "C" fn nautilus_module_list_types(types: *mut *const glib::ffi::GType, count: *mut c_int) {
    // SAFETY: Nautilus passes two writable out parameters. This module provides no menu types.
    unsafe {
        *types = ptr::null();
        *count = 0;
    }
}

#[no_mangle]
extern "C" fn nautilus_module_shutdown() {}
