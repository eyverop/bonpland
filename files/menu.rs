use std::ffi::CStr;

fn supported(mime: &str) -> bool {
    matches!(
        mime,
        "image/jpeg" | "image/png" | "image/webp" | "image/bmp" | "image/tiff" | "image/gif"
    )
}

fn label(language: &str) -> &'static CStr {
    match language.split(['_', '-', '.', '@']).next() {
        Some("es") => c"Editar",
        Some("zh") => c"编辑",
        _ => c"Edit",
    }
}

#[cfg(target_os = "linux")]
pub mod provider {
    use super::{label, supported, CStr};
    use crate::{get_file_items, glib, GetItems};
    use glib::{
        ffi::{self, GList, GType},
        gobject_ffi::{self as gobject, GObject, GObjectClass, GTypeInterface},
        prelude::*,
        translate::{from_glib_full, IntoGlibPtr},
    };
    use std::{
        ffi::{c_char, c_int, c_void, CString},
        mem::{size_of, transmute},
        os::unix::ffi::OsStringExt,
        panic::catch_unwind,
        ptr,
        sync::OnceLock,
    };

    const EDITOR: &CStr = c"/usr/local/share/bonpland-photos/bonpland-photos";

    #[link(name = "gmodule-2.0")]
    extern "C" {
        fn g_module_make_resident(module: *mut c_void);
    }

    // The static GType and GTK callbacks outlive Nautilus' module handle.
    #[no_mangle]
    unsafe extern "C" fn g_module_check_init(module: *mut c_void) -> *const c_char {
        g_module_make_resident(module);
        ptr::null()
    }

    #[repr(C)]
    struct NautilusMenuProviderInterface {
        parent: GTypeInterface,
        get_file_items: Option<GetItems<GList>>,
        get_background_items: Option<GetItems<GObject>>,
    }

    unsafe extern "C" fn init(interface: *mut c_void, _: *mut c_void) {
        let interface = &mut *interface.cast::<NautilusMenuProviderInterface>();
        interface.get_file_items = Some(get_file_items);
        interface.get_background_items = None;
    }

    type GetType = unsafe extern "C" fn() -> GType;
    type FileString = unsafe extern "C" fn(*mut c_void) -> *mut c_char;
    type NewItem = unsafe extern "C" fn(
        *const c_char,
        *const c_char,
        *const c_char,
        *const c_char,
    ) -> *mut GObject;

    struct Provider {
        ty: GType,
        mime: FileString,
        uri: FileString,
        new_item: NewItem,
    }

    static PROVIDER: OnceLock<Option<Provider>> = OnceLock::new();

    pub fn register() {
        // Resolve Nautilus' own symbols without linking a specific libnautilus-extension.
        PROVIDER.get_or_init(|| unsafe {
            macro_rules! symbol {
                ($name:literal, $ty:ty) => {{
                    let address = libc::dlsym(libc::RTLD_DEFAULT, $name.as_ptr());
                    if address.is_null() {
                        return None;
                    }
                    transmute::<*mut c_void, $ty>(address)
                }};
            }
            let interface = symbol!(c"nautilus_menu_provider_get_type", GetType)();
            if interface == 0 {
                return None;
            }
            let mime = symbol!(c"nautilus_file_info_get_mime_type", FileString);
            let uri = symbol!(c"nautilus_file_info_get_uri", FileString);
            let new_item = symbol!(c"nautilus_menu_item_new", NewItem);
            let ty = gobject::g_type_register_static_simple(
                gobject::G_TYPE_OBJECT,
                c"BonplandPhotosMenuProvider".as_ptr(),
                size_of::<GObjectClass>() as u32,
                None,
                size_of::<GObject>() as u32,
                None,
                gobject::G_TYPE_FLAG_NONE,
            );
            if ty == 0 {
                return None;
            }
            let info = gobject::GInterfaceInfo {
                interface_init: Some(init),
                interface_finalize: None,
                interface_data: ptr::null_mut(),
            };
            gobject::g_type_add_interface_static(ty, interface, &info);
            Some(Provider {
                ty,
                mime,
                uri,
                new_item,
            })
        });
    }

    #[no_mangle]
    unsafe extern "C" fn nautilus_module_list_types(types: *mut *const GType, count: *mut c_int) {
        if let Some(Some(provider)) = PROVIDER.get() {
            *types = &provider.ty;
            *count = 1;
        } else {
            *types = ptr::null();
            *count = 0;
        }
    }

    #[no_mangle]
    extern "C" fn nautilus_module_shutdown() {}

    fn local_path(uri: &str) -> Option<CString> {
        let (path, host) = glib::filename_from_uri(uri).ok()?;
        if host.is_some_and(|h| !h.is_empty() && !h.eq_ignore_ascii_case("localhost")) {
            return None;
        }
        CString::new(path.into_os_string().into_vec()).ok()
    }

    unsafe fn item(files: *mut GList) -> Option<glib::Object> {
        let provider = PROVIDER.get()?.as_ref()?;
        let file = files.as_ref()?;
        if !file.next.is_null() || file.data.is_null() {
            return None;
        }
        let mime: Option<glib::GString> = from_glib_full((provider.mime)(file.data));
        if !supported(&mime?)
            || ffi::g_file_test(EDITOR.as_ptr(), ffi::G_FILE_TEST_IS_REGULAR) == 0
            || ffi::g_file_test(EDITOR.as_ptr(), ffi::G_FILE_TEST_IS_EXECUTABLE) == 0
        {
            return None;
        }
        let uri: Option<glib::GString> = from_glib_full((provider.uri)(file.data));
        let path = local_path(&uri?)?;
        let languages = glib::language_names();
        let text = label(languages.first().map_or("", |l| l.as_str()));
        let item: Option<glib::Object> = from_glib_full((provider.new_item)(
            c"BonplandPhotos::edit".as_ptr(),
            text.as_ptr(),
            text.as_ptr(),
            ptr::null(),
        ));
        let item = item?;
        item.connect("activate", false, move |_| {
            // Keep the original filename bytes and inherit Nautilus' environment.
            let mut argv = [
                EDITOR.as_ptr().cast_mut(),
                path.as_ptr().cast_mut(),
                ptr::null_mut(),
            ];
            let mut error = ptr::null_mut();
            ffi::g_spawn_async(
                ptr::null(),
                argv.as_mut_ptr(),
                ptr::null_mut(),
                ffi::G_SPAWN_DEFAULT,
                None,
                ptr::null_mut(),
                ptr::null_mut(),
                &mut error,
            );
            if !error.is_null() {
                let error: glib::Error = from_glib_full(error);
                glib::g_warning!("BonplandPhotos", "{}", error);
            }
            None
        });
        Some(item)
    }

    pub unsafe fn items(files: *mut GList) -> *mut GList {
        let Ok(Some(item)) = catch_unwind(|| item(files)) else {
            return ptr::null_mut();
        };
        // Nautilus owns both the new list and its item. The selection is borrowed.
        let item: *mut GObject = item.into_glib_ptr();
        ffi::g_list_prepend(ptr::null_mut(), item.cast())
    }

    #[test]
    fn local_filenames() {
        assert!(local_path("sftp://server/a.jpg").is_none());
        assert!(local_path("file://server/a.jpg").is_none());
        let path = local_path("file:///tmp/a%20%22%27%FF.jpg").unwrap();
        assert_eq!(path.as_bytes(), b"/tmp/a \"'\xff.jpg");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn image_types() {
        for format in ["jpeg", "png", "webp", "bmp", "tiff", "gif"] {
            assert!(supported(&format!("image/{format}")));
        }
        for mime in ["", "image/svg+xml", "image/jpg", "image/pngx", "text/plain"] {
            assert!(!supported(mime));
        }
    }

    #[test]
    fn edit_label() {
        assert_eq!(label("es"), c"Editar");
        assert_eq!(label("es_CO.UTF-8"), c"Editar");
        assert_eq!(label("zh_CN"), c"编辑");
        assert_eq!(label("zh-Hant"), c"编辑");
        for lang in ["C", "en_US", "fr", "est", ""] {
            assert_eq!(label(lang), c"Edit");
        }
    }
}
