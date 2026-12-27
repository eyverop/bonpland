//! Nautilus loads the module system-wide. Only the wheel gesture is opt-in.
mod menu;
use glib::ffi::GList;
use gtk::{gio, glib, prelude::*};
use std::{ffi::c_void, sync::Once};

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

type GetItems<T> = unsafe extern "C" fn(*mut c_void, *mut T) -> *mut GList;

unsafe extern "C" fn get_file_items(_: *mut c_void, files: *mut GList) -> *mut GList {
    menu::provider::items(files)
}

#[no_mangle]
extern "C" fn nautilus_module_initialize(_: *mut c_void) {
    static START: Once = Once::new();
    menu::provider::register();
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
