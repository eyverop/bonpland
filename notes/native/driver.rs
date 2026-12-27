//! Only compiled into the test executable. Requests use inherited pipes, never a listener.
use super::{app::Notes, export, flag, s, search, store::Store, Result, V};
use gtk::{gio, prelude::*};
use serde_json::json;
use std::{
    io::{self, BufRead, Write},
    os::fd::AsFd,
    path::PathBuf,
    rc::Rc,
};
use webkit6::prelude::*;

fn reply(value: Result<V>) {
    let message = match value {
        Ok(data) => json!([true, data]),
        Err(e) => json!([false, e.to_string()]),
    };
    println!("{message}");
    let _ = io::stdout().flush();
}
fn operation(store: &Store, request: &V) -> Result<V> {
    let a = &request["args"];
    match s(&request["name"]) {
        "_clean" => store.clean()?,
        "_templates" => return Ok(json!(store.templates()?)),
        "_picture" => return Ok(json!(store.picture(s(&a["id"]), flag(&a["small"]))?)),
        "_file" => return Ok(json!(store.file(s(&a["id"]))?)),
        "_query" => return Ok(json!(search::compile(s(&a["query"]))?)),
        "_markdown" => return Ok(json!(export::markdown(&a["blocks"], &Default::default()))),
        "_begin" => store.db.execute_batch("BEGIN IMMEDIATE")?,
        "_commit" => store.db.execute_batch("COMMIT")?,
        "_rollback" => store.db.execute_batch("ROLLBACK")?,
        "_write" => {
            store.write(s(&a["identifier"]), &a["blocks"], None)?;
        }
        "_sql" => {
            return Ok(V::Array(
                store.rows(s(&a["sql"]), super::array(&a["values"]))?,
            ))
        }
        name => return store.call(name, a),
    }
    Ok(V::Null)
}
pub fn store(mode: &str) -> Result<()> {
    let args: Vec<PathBuf> = std::env::args_os().skip(2).map(PathBuf::from).collect();
    let store = Store::open(args[0].clone(), args[1].clone(), "Notes")?;
    if mode == "--test-kill" {
        let note = store.call("create", &json!({}))?["identifier"].take();
        println!("{}", s(&note));
        for n in 0..1_000_000_000 {
            store.call("save",&json!({"identifier":note,"blocks":[{"style":"title","runs":[{"text":n.to_string()}]},{"style":"body","runs":[{"text":"x".repeat(50000)}]}]}))?;
            store.call("session", &json!({"session":{"n":n}}))?;
            println!("{n}");
        }
    }
    reply(Ok(V::Null));
    for line in io::stdin().lock().lines() {
        reply(operation(&store, &serde_json::from_str(&line?)?));
    }
    Ok(())
}
async fn inspect(host: &Notes, req: &V) -> Result<V> {
    match s(&req["name"]) {
        "state" => Ok(
            json!({"ready":host.ready.get(),"insets":host.insets(),"zoom":host.view.zoom_level()}),
        ),
        "broken" => {
            host.broken.set(flag(&req["value"]));
            Ok(V::Null)
        }
        "close" => {
            host.window.close();
            Ok(V::Null)
        }
        "js" => {
            let result = host
                .view
                .call_async_javascript_function_future(s(&req["value"]), None, None, None)
                .await?;
            Ok(serde_json::from_str(
                result.to_json(0).as_deref().unwrap_or("null"),
            )?)
        }
        _ => Err("Unknown command.".into()),
    }
}
pub fn inside(host: Rc<Notes>) {
    let fd = io::stdin().as_fd().try_clone_to_owned().unwrap();
    let input = gio::DataInputStream::new(&gio::UnixInputStream::take_fd(fd));
    glib::spawn_future_local(async move {
        while let Ok(Some(line)) = input.read_line_utf8_future(glib::Priority::DEFAULT).await {
            let req: V = serde_json::from_str(&line).unwrap();
            reply(inspect(&host, &req).await);
        }
        host.window.close();
    });
}
