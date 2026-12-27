//! Only compiled into the test executable. Requests use inherited pipes, never a listener.
use crate::app::Photos;
use gtk::{gio, prelude::*};
use photos::Result;
use serde_json::{json, Value as V};
use std::{
    io::{self, Write},
    os::fd::AsFd,
    rc::Rc,
};
use webkit6::prelude::*;

async fn inspect(host: &Photos, request: &V) -> Result<V> {
    match request["name"].as_str().unwrap_or_default() {
        "state" => Ok(json!({"ready": host.ready.get(), "insets": host.insets()})),
        "close" => {
            host.window.close();
            Ok(V::Null)
        }
        "js" => {
            let script = request["value"].as_str().unwrap_or_default();
            let view = &host.view;
            let answer = view.call_async_javascript_function_future(script, None, None, None);
            let answer = answer.await?.to_json(0);
            Ok(serde_json::from_str(answer.as_deref().unwrap_or("null"))?)
        }
        _ => Err("Unknown command.".into()),
    }
}

pub fn inside(host: Rc<Photos>) {
    let input = io::stdin().as_fd().try_clone_to_owned().unwrap();
    let input = gio::DataInputStream::new(&gio::UnixInputStream::take_fd(input));
    glib::spawn_future_local(async move {
        while let Ok(Some(line)) = input.read_line_utf8_future(glib::Priority::DEFAULT).await {
            let request: V = serde_json::from_str(&line).unwrap();
            let answer = match inspect(&host, &request).await {
                Ok(value) => json!([true, value]),
                Err(e) => json!([false, e.to_string()]),
            };
            println!("{answer}");
            let _ = io::stdout().flush();
        }
        host.window.close();
    });
}
