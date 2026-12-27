//! Nautilus 42 passes the GTK 3 window to both menu callbacks.
#[path = "../menu.rs"]
mod menu;
use glib::{self, ffi::GList};
use std::ffi::c_void;

type GetItems<T> = unsafe extern "C" fn(*mut c_void, *mut c_void, *mut T) -> *mut GList;

unsafe extern "C" fn get_file_items(
    _: *mut c_void,
    _: *mut c_void,
    files: *mut GList,
) -> *mut GList {
    menu::provider::items(files)
}

#[no_mangle]
extern "C" fn nautilus_module_initialize(_: *mut c_void) {
    menu::provider::register();
}
