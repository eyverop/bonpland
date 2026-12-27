use super::{array, flag, s, Result, V};
use crate::{
    digest::{self, Digest},
    search::{compile, fold, period},
};
use glib::DateTime;
use rusqlite::{
    functions::FunctionFlags,
    params_from_iter,
    types::{Value as Sql, ValueRef},
    Connection,
};
use serde_json::json;
use std::{
    collections::{HashMap, HashSet},
    fs,
    path::PathBuf,
    time::SystemTime,
};

const ROW: &str = r#"SELECT n.id, n.uuid, n.title, n.folder, f.name AS folderName, n.created, n.modified, n.pinned, n.deleted, n.files, n.preview, n.thumb, n.words, n.chars, n.items, n.done,
  (SELECT json_group_array(label) FROM refs WHERE note = n.id AND kind = 'tag') AS tags FROM notes n JOIN folders f ON f.id = n.folder "#;
const MISSING: &str = "This note no longer exists.";
const NO_FOLDER: &str = "This folder no longer exists.";
const DAY: i64 = 86_400_000;
pub fn now() -> i64 {
    SystemTime::now()
        .duration_since(SystemTime::UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis() as i64
}
fn bind(v: &V) -> Sql {
    match v {
        V::Null => Sql::Null,
        V::Bool(b) => Sql::Integer(i64::from(*b)),
        V::Number(n) => Sql::Integer(n.as_i64().unwrap_or_default()),
        V::String(t) => Sql::Text(t.clone()),
        _ => Sql::Text(v.to_string()),
    }
}
macro_rules! args {($($a:expr),* $(,)?)=>{&[$(json!($a)),*]};}
pub struct Store {
    pub db: Connection,
    pub home: PathBuf,
    pub files: PathBuf,
    pub downloads: PathBuf,
    new: bool,
}
impl Store {
    pub fn open(home: PathBuf, downloads: PathBuf, first: &str) -> Result<Self> {
        use std::os::unix::fs::DirBuilderExt;
        let files = home.join("files");
        fs::DirBuilder::new()
            .recursive(true)
            .mode(0o700)
            .create(&files)?;
        let db = Connection::open(home.join("notes.db"))?;
        db.create_scalar_function(
            "fold",
            1,
            FunctionFlags::SQLITE_UTF8 | FunctionFlags::SQLITE_DETERMINISTIC,
            |ctx| Ok(fold(&ctx.get::<String>(0)?)),
        )?;
        db.execute_batch("PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL; PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;")?;
        let new = db.query_row("PRAGMA user_version", [], |r| r.get::<_, i64>(0))? == 0;
        if new {
            let tx = db.unchecked_transaction()?;
            tx.execute_batch(include_str!("schema.sql"))?;
            tx.execute("INSERT INTO folders VALUES (1,NULL,?,NULL)", [first])?;
            tx.execute_batch("PRAGMA user_version=1")?;
            tx.commit()?;
        }
        let store = Self {
            db,
            home,
            files,
            downloads,
            new,
        };
        store.clean()?;
        Ok(store)
    }
    pub fn transaction<T>(&self, work: impl FnOnce() -> Result<T>) -> Result<T> {
        let tx = rusqlite::Transaction::new_unchecked(
            &self.db,
            rusqlite::TransactionBehavior::Immediate,
        )?;
        let result = work()?;
        tx.commit()?;
        Ok(result)
    }
    pub fn exec(&self, sql: &str, values: &[V]) -> Result<()> {
        self.db
            .execute(sql, params_from_iter(values.iter().map(bind)))?;
        Ok(())
    }
    pub fn rows(&self, sql: &str, values: &[V]) -> Result<Vec<V>> {
        let mut stmt = self.db.prepare(sql)?;
        let cols: Vec<_> = stmt.column_names().into_iter().map(str::to_owned).collect();
        let mut rows = stmt.query(params_from_iter(values.iter().map(bind)))?;
        let mut items = Vec::new();
        while let Some(row) = rows.next()? {
            let mut item = serde_json::Map::with_capacity(cols.len());
            for (i, name) in cols.iter().enumerate() {
                let v = match row.get_ref(i)? {
                    ValueRef::Null => V::Null,
                    ValueRef::Integer(n) => json!(n),
                    ValueRef::Real(n) => json!(n),
                    ValueRef::Text(t) => json!(std::str::from_utf8(t)?),
                    ValueRef::Blob(_) => return Err("Unexpected binary data.".into()),
                };
                item.insert(name.clone(), v);
            }
            items.push(V::Object(item));
        }
        Ok(items)
    }
    pub fn row(&self, sql: &str, values: &[V]) -> Result<V> {
        Ok(self
            .rows(sql, values)?
            .into_iter()
            .next()
            .unwrap_or_default())
    }
    pub fn clean(&self) -> Result<()> {
        let unused=self.transaction(||{
            self.exec("DELETE FROM notes WHERE deleted < ?",args![now()-30*DAY])?;
            let rows=self.rows("SELECT id FROM files WHERE created < ? AND id NOT IN (SELECT value FROM refs WHERE kind = 'file')",args![now()-DAY])?;
            for row in &rows{self.exec("DELETE FROM files WHERE id = ?",args![row["id"]])?;}
            Ok(rows)
        })?;
        if !unused.is_empty() {
            let ids: HashSet<_> = unused.iter().map(|r| s(&r["id"])).collect();
            for entry in fs::read_dir(&self.files)? {
                let entry = entry?;
                let name = entry.file_name();
                let name = name.to_string_lossy();
                if ids.contains(name.split('.').next().unwrap_or("")) {
                    fs::remove_file(entry.path())?;
                }
            }
        }
        Ok(())
    }
    pub fn get(&self, key: &str, default: V) -> Result<V> {
        let row = self.row("SELECT value FROM state WHERE key=?", args![key])?;
        if row.is_null() {
            Ok(default)
        } else {
            Ok(serde_json::from_str(s(&row["value"]))?)
        }
    }
    pub fn put(&self, key: &str, value: &V) -> Result<()> {
        self.exec(
            "INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            args![key, value.to_string()],
        )
    }
    fn filter(&self, view: &str, a: &V) -> Result<(String, Vec<V>)> {
        let (sql, values) = match view {
            "deleted" => return Ok(("n.deleted IS NOT NULL".into(), vec![])),
            "folder" => {
                let row = self.row("SELECT query FROM folders WHERE id=?", args![a["folderId"]])?;
                if row.is_null() {
                    return Err(NO_FOLDER.into());
                }
                if !s(&row["query"]).is_empty() {
                    compile(s(&row["query"]))?
                } else {
                    ("n.folder = ?".into(), vec![a["folderId"].clone()])
                }
            }
            "search" => compile(s(&a["query"]))?,
            "tag" => (
                "n.id IN (SELECT note FROM refs WHERE kind='tag' AND value=?)".into(),
                vec![json!(fold(s(&a["tag"])))],
            ),
            "day" => {
                let (start, end) = period(s(&a["day"]))?;
                let name = if a["field"] == "created" {
                    "created"
                } else {
                    "modified"
                };
                (
                    format!("n.{name} >= ? AND n.{name} < ?"),
                    vec![json!(start), json!(end)],
                )
            }
            "today" | "week" => {
                let day = DateTime::now_local()?
                    .add_days(if view == "week" { -6 } else { 0 })?
                    .format("%Y-%m-%d")?;
                ("n.modified >= ?".into(), vec![json!(period(&day)?.0)])
            }
            _ => (
                match view {
                    "all" | "recent" => "1",
                    "pinned" => "n.pinned",
                    "checklists" => "n.items > 0",
                    "attachments" => "n.files > 0",
                    _ => return Err("Unknown view.".into()),
                }
                .into(),
                vec![],
            ),
        };
        Ok((format!("n.deleted IS NULL AND ({sql})"), values))
    }
    fn count(&self, sql: &str, values: &[V]) -> Result<V> {
        Ok(self.row(
            &format!("SELECT count(*) AS total FROM notes n WHERE {sql}"),
            values,
        )?["total"]
            .take())
    }
    fn activity(&self) -> Result<V> {
        let end = DateTime::now_local()?;
        let days = 363 + end.day_of_week();
        let start = end.add_days(-days)?;
        let mut result = json!({"start":start.format("%Y-%m-%d")?.as_str(),"end":end.format("%Y-%m-%d")?.as_str()});
        let since = period(s(&result["start"]))?.0;
        let dates = (0..=days)
            .map(|n| Ok(start.add_days(n)?.format("%Y-%m-%d")?.to_string()))
            .collect::<Result<Vec<_>>>()?;
        for field in ["created", "modified"] {
            let rows=self.rows(&format!("SELECT date({field}/1000,'unixepoch','localtime') AS day, count(*) AS total FROM notes WHERE deleted IS NULL AND {field}>=? GROUP BY day"),args![since])?;
            let map: HashMap<_, _> = rows
                .iter()
                .map(|r| (s(&r["day"]), r["total"].as_i64().unwrap_or_default()))
                .collect();
            result[field] = json!(dates
                .iter()
                .map(|d| map.get(d.as_str()).copied().unwrap_or_default())
                .collect::<Vec<_>>());
        }
        Ok(result)
    }
    fn bootstrap(&self) -> Result<V> {
        let mut counts = json!({});
        for view in [
            "all",
            "pinned",
            "today",
            "week",
            "checklists",
            "attachments",
            "deleted",
        ] {
            let (sql, values) = self.filter(view, &V::Null)?;
            counts[view] = self.count(&sql, &values)?;
        }
        let rows=self.rows("SELECT f.*, (SELECT count(*) FROM notes n WHERE n.folder=f.id AND n.deleted IS NULL) AS size FROM folders f",&[])?;
        let lookup: HashMap<_, _> = rows
            .iter()
            .map(|r| (r["id"].as_i64().unwrap(), r))
            .collect();
        let mut folders = vec![];
        for row in &rows {
            let smart = !s(&row["query"]).is_empty();
            let size = if smart {
                let (sql, values) = compile(s(&row["query"]))?;
                self.count(&format!("n.deleted IS NULL AND {sql}"), &values)?
            } else {
                row["size"].clone()
            };
            let mut path = vec![s(&row["name"])];
            let mut parent = row["parent"].as_i64();
            while let Some(id) = parent {
                let folder = lookup.get(&id).ok_or(NO_FOLDER)?;
                if path.len() > rows.len() {
                    return Err("A folder cannot go inside itself.".into());
                }
                path.push(s(&folder["name"]));
                parent = folder["parent"].as_i64();
            }
            path.reverse();
            folders.push(json!({"id":row["id"],"name":row["name"],"kind":if smart{"smart"}else{"folder"},"query":row["query"],"parentId":row["parent"],"noteCount":size,"path":path.join("/")}));
        }
        let tags=self.rows("SELECT min(label) AS name,count(*) AS count FROM refs JOIN notes n ON n.id=note WHERE kind='tag' AND n.deleted IS NULL GROUP BY value ORDER BY value",&[])?;
        Ok(json!({"folders":folders,"tags":tags,"counts":counts,"activity":self.activity()?}))
    }

    fn notes(&self, suffix: &str, values: &[V]) -> Result<Vec<V>> {
        let mut rows = self.rows(&format!("{ROW} {suffix}"), values)?;
        for r in &mut rows {
            let checklist = if r["items"] == 0 {
                V::Null
            } else {
                json!({"done":r["done"],"total":r["items"]})
            };
            r["tags"] = serde_json::from_str(s(&r["tags"]))?;
            r["pinned"] = json!(r["pinned"] != 0);
            r["checklist"] = checklist;
            let obj = r.as_object_mut().unwrap();
            obj.remove("done");
            obj.remove("items");
            for (old, new) in [
                ("uuid", "identifier"),
                ("folder", "folderId"),
                ("folderName", "folder"),
                ("files", "attachmentCount"),
                ("preview", "bodyPreview"),
                ("words", "wordCount"),
                ("chars", "charCount"),
            ] {
                let val = obj.remove(old).unwrap();
                obj.insert(new.into(), val);
            }
        }
        Ok(rows)
    }
    fn list(&self, a: &V) -> Result<V> {
        let view = s(&a["view"]);
        let (sql, mut values) = self.filter(view, a)?;
        let mut order = match s(&a["sort"]) {
            "created" => "n.created DESC",
            "title" => "n.ftitle",
            _ => "n.modified DESC",
        }
        .to_owned();
        if view == "deleted" {
            order = "n.deleted DESC".into();
        } else if a["sort"] != "title" && !matches!(view, "pinned" | "recent") {
            order = format!("n.pinned DESC, {order}");
        }
        let total = self.count(&sql, &values)?;
        let limit = a["limit"].as_u64().unwrap_or(80).min(i64::MAX as u64 - 1);
        let cursor = a["cursor"]
            .as_u64()
            .unwrap_or_default()
            .min(i64::MAX as u64);
        values.extend([json!(limit + 1), json!(cursor)]);
        let mut rows = self.notes(
            &format!("WHERE {sql} ORDER BY {order}, n.id LIMIT ? OFFSET ?"),
            &values,
        )?;
        let next = if rows.len() > limit as usize {
            rows.pop();
            json!(cursor + limit)
        } else {
            V::Null
        };
        Ok(json!({"items":rows,"nextCursor":next,"total":total}))
    }
    pub fn blocks(&self, id: &str) -> Result<V> {
        let row = self.row("SELECT blocks FROM notes WHERE uuid=?", args![id])?;
        if row.is_null() {
            return Err(MISSING.into());
        }
        Ok(serde_json::from_str(s(&row["blocks"]))?)
    }
    pub fn find(&self, id: &str) -> Result<V> {
        self.notes("WHERE n.uuid=?", args![id])?
            .pop()
            .ok_or_else(|| MISSING.into())
    }
    fn about(&self, id: &str, d: Digest) -> Result<V> {
        let mut info = self.find(id)?;
        let back=self.rows("SELECT n.uuid AS identifier,n.title,f.name AS folder FROM notes n JOIN folders f ON f.id=n.folder WHERE n.deleted IS NULL AND n.uuid!=? AND n.id IN (SELECT note FROM refs WHERE kind='link' AND value=?) ORDER BY n.modified DESC",args![id,id])?;
        let mut seen = HashSet::new();
        let mut files = vec![];
        for key in d.files {
            if seen.insert(key.clone()) {
                let file =
                    self.row("SELECT id,name,mime,size FROM files WHERE id=?", args![key])?;
                if !file.is_null() {
                    files.push(file);
                }
            }
        }
        info["outline"] = V::Array(d.outline);
        info["links"] = V::Array(d.links);
        info["attachments"] = V::Array(files);
        info["backlinks"] = V::Array(back);
        Ok(info)
    }
    fn detail(&self, id: &str) -> Result<V> {
        let blocks = self.blocks(id)?;
        let mut result = self.about(id, Digest::new(&blocks))?;
        result["blocks"] = blocks;
        Ok(result)
    }

    pub fn write(&self, id: &str, blocks: &V, modified: Option<i64>) -> Result<Digest> {
        let d = Digest::new(blocks);
        let n=self.db.execute("UPDATE notes SET title=?,ftitle=?,folded=?,preview=?,thumb=?,files=?,words=?,chars=?,items=?,done=?,blocks=?,modified=coalesce(?,modified) WHERE uuid=?",
            rusqlite::params![d.title,d.ftitle,d.folded,d.preview,d.thumb,d.files.len(),d.words,d.chars,d.items,d.done,blocks.to_string(),modified,id])?;
        if n == 0 {
            return Err(MISSING.into());
        }
        let key: i64 = self
            .db
            .query_row("SELECT id FROM notes WHERE uuid=?", [id], |r| r.get(0))?;
        self.db.execute("DELETE FROM refs WHERE note=?", [key])?;
        let mut insert = self.db.prepare("INSERT INTO refs VALUES (?,?,?,?)")?;
        for ((kind, value), label) in &d.refs {
            insert.execute(rusqlite::params![key, kind, value, label])?;
        }
        Ok(d)
    }
    fn real_folder(&self, id: &V) -> Result<bool> {
        Ok(!self
            .row(
                "SELECT id FROM folders WHERE id=? AND query IS NULL",
                args![id],
            )?
            .is_null())
    }
    fn create(&self, a: &V) -> Result<V> {
        let id = glib::uuid_string_random().to_string();
        let when = now();
        let folder = if self.real_folder(&a["folder"])? {
            a["folder"].clone()
        } else {
            json!(1)
        };
        let blank = json!([{"style":"title","runs":[]}]);
        let blocks = if array(&a["blocks"]).is_empty() {
            &blank
        } else {
            &a["blocks"]
        };
        let d=self.transaction(||{
            self.exec("INSERT INTO notes (uuid,folder,blocks,title,ftitle,folded,preview,files,words,chars,items,done,created,modified) VALUES (?,?,'','','','','',0,0,0,0,0,?,?)",args![id,folder,when,when])?;
            self.write(&id,blocks,None)
        })?;
        let mut info = self.about(&id, d)?;
        info["blocks"] = blocks.clone();
        Ok(info)
    }
    fn folders(&self, name: &str, a: &V) -> Result<V> {
        let id = &a["id"];
        let parent = &a["parent"];
        match name {
            "folder_create" | "folder_update" => {
                if let Some(q) = a["query"].as_str() {
                    compile(q)?;
                    if name == "folder_create" && q.trim().is_empty() {
                        return Err("A smart folder needs a search.".into());
                    }
                }
                if name == "folder_create" {
                    self.exec(
                        "INSERT INTO folders (parent,name,query) VALUES (?,?,?)",
                        args![parent, a["name"], a["query"]],
                    )?;
                    return Ok(json!(self.db.last_insert_rowid()));
                }
                self.exec(
                    "UPDATE folders SET name=?,query=? WHERE id=?",
                    args![a["name"], a["query"], id],
                )?;
            }
            "folder_move" => {
                let mut above = parent.clone();
                while !above.is_null() {
                    if above == *id {
                        return Err("A folder cannot go inside itself.".into());
                    }
                    above = self.row("SELECT parent FROM folders WHERE id=?", args![above])?
                        ["parent"]
                        .take();
                }
                self.exec("UPDATE folders SET parent=? WHERE id=?", args![parent, id])?;
            }
            "folder_delete" => {
                if id == 1 {
                    return Err("The first folder always stays.".into());
                }
                self.transaction(||{
                    self.exec("WITH RECURSIVE inside (id) AS (SELECT ? UNION SELECT f.id FROM folders f JOIN inside ON f.parent=inside.id)
                        UPDATE notes SET folder=1,deleted=coalesce(deleted,?) WHERE folder IN (SELECT id FROM inside)",args![id,now()])?;
                    self.exec("DELETE FROM folders WHERE id=?",args![id])
                })?;
            }
            _ => return Err(format!("Unknown operation {name}").into()),
        }
        Ok(V::Null)
    }
    pub fn call(&self, name: &str, a: &V) -> Result<V> {
        let id = s(&a["identifier"]);
        match name {
            "start" => {
                return Ok(
                    json!({"new":self.new,"settings":self.get("settings",json!({}))?,"session":self.get("session",V::Null)?,"saved":self.get("saved",json!([]))?,"templates":self.templates()?,"bootstrap":self.bootstrap()?}),
                )
            }
            "settings" | "session" => self.put(name, &a[name])?,
            "save_search" | "delete_search" => {
                let mut saved = self.get("saved", json!([]))?;
                let items = saved.as_array_mut().ok_or("Invalid saved searches.")?;
                if name == "save_search" {
                    compile(s(&a["query"]))?;
                    items.push(json!({"id":glib::uuid_string_random().replace('-',""),"name":a["name"],"query":a["query"]}));
                } else {
                    items.retain(|i| i["id"] != a["id"]);
                }
                self.put("saved", &saved)?;
                return Ok(saved);
            }
            "bootstrap" => return self.bootstrap(),
            "list" => return self.list(a),
            "mentions" => {
                let needle = fold(s(&a["query"]));
                return Ok(V::Array(self.notes("WHERE n.deleted IS NULL AND instr(n.ftitle,?) ORDER BY instr(n.ftitle,?)=1 DESC,n.modified DESC LIMIT 12",args![needle,needle])?));
            }
            "detail" => return self.detail(id),
            "create" => return self.create(a),
            "save" => {
                let d = self.transaction(|| self.write(id, &a["blocks"], Some(now())))?;
                return self.about(id, d);
            }
            "discard" => {
                if digest::blank(&self.blocks(id)?) {
                    self.exec("DELETE FROM notes WHERE uuid=?", args![id])?;
                    return Ok(json!(true));
                }
            }
            "pin" => self.exec(
                "UPDATE notes SET pinned=? WHERE uuid=?",
                args![flag(&a["pinned"]), id],
            )?,
            "erase" | "move" | "restore" | "trash" => {
                if name == "move" && !self.real_folder(&a["folder"])? {
                    return Err(NO_FOLDER.into());
                }
                self.transaction(|| {
                    let when = now();
                    if name == "erase" && a["identifiers"].is_null() {
                        return self.exec("DELETE FROM notes WHERE deleted IS NOT NULL", &[]);
                    }
                    for key in array(&a["identifiers"]) {
                        match name {
                            "move" => self.exec(
                                "UPDATE notes SET folder=?,deleted=NULL WHERE uuid=?",
                                args![a["folder"], key],
                            )?,
                            "trash" => self.exec(
                                "UPDATE notes SET deleted=? WHERE uuid=?",
                                args![when, key],
                            )?,
                            "restore" => {
                                self.exec("UPDATE notes SET deleted=NULL WHERE uuid=?", args![key])?
                            }
                            _ => self.exec(
                                "DELETE FROM notes WHERE deleted IS NOT NULL AND uuid=?",
                                args![key],
                            )?,
                        }
                    }
                    Ok(())
                })?;
            }
            "tag" => {
                let mut blocks = self.blocks(id)?;
                digest::edit_tag(&mut blocks, s(&a["tag"]), flag(&a["add"]));
                self.transaction(|| self.write(id, &blocks, Some(now())))?;
                return self.detail(id);
            }
            "markdown" | "export" => return self.export(name, a),
            n if n.starts_with("folder_") => return self.folders(n, a),
            _ => return self.documents(name, a),
        }
        Ok(V::Null)
    }
}
