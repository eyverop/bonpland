use super::{array, documents::free, flag, s, store::Store, Result, V};
use regex::Regex;
use serde_json::json;
use std::{collections::HashMap, fs, path::Path, sync::LazyLock};

type Names = HashMap<String, String>;
fn quote(t: &str) -> String {
    t.replace('%', "%25")
        .replace(' ', "%20")
        .replace('(', "%28")
        .replace(')', "%29")
}
fn escape(t: &str) -> String {
    t.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&#x27;")
}
fn link(names: &Names, b: &V) -> String {
    names
        .get(s(&b["file"]))
        .map(|p| quote(p))
        .unwrap_or_default()
}
fn runs(r: &V, renderer: fn(&V) -> String) -> String {
    array(r).iter().map(renderer).collect()
}
fn md_run(r: &V) -> String {
    let text = s(&r["text"]);
    let mut value = String::new();
    if flag(&r["monospaced"]) {
        value = format!("`{text}`");
    } else {
        for c in text.chars() {
            if "\\`*_[]<>".contains(c) {
                value.push('\\');
            }
            value.push(c);
        }
    }
    if value.trim().is_empty() {
        return value;
    }
    let mut core = value.trim().to_owned();
    for (name, open, close) in [
        ("bold", "**", "**"),
        ("italic", "*", "*"),
        ("strikethrough", "~~", "~~"),
        ("underlined", "<u>", "</u>"),
        ("highlight", "==", "=="),
    ] {
        if flag(&r[name]) {
            core = format!("{open}{core}{close}");
        }
    }
    if !s(&r["link"]).is_empty() {
        core = format!("[{core}]({})", quote(s(&r["link"])));
    }
    format!(
        "{}{}{}",
        &value[..value.len() - value.trim_start().len()],
        core,
        &value[value.trim_end().len()..]
    )
}
fn is_list(style: &str) -> bool {
    matches!(style, "numbered" | "bulleted" | "dashed" | "checklist")
}
fn first(b: &V) -> i64 {
    b["start"].as_i64().filter(|n| *n != 0).unwrap_or(1)
}
pub fn markdown(blocks: &V, names: &Names) -> String {
    let mut lines = vec![];
    let mut numbers = HashMap::new();
    let mut previous = "";
    for b in array(blocks) {
        let style = s(&b["style"]);
        let indent = b["indent"].as_u64().unwrap_or_default().min(10000) as usize;
        let mut text = runs(&b["runs"], md_run).replace('\n', "  \n");
        if style == "numbered" {
            numbers.retain(|level, _| *level <= indent);
            numbers
                .entry(indent)
                .and_modify(|n| *n += 1)
                .or_insert_with(|| first(b));
        } else if !is_list(style) {
            numbers.clear();
        }
        match style {
            "table" => {
                let mut rows = vec![];
                for row in array(&b["rows"]) {
                    let cells = array(row)
                        .iter()
                        .map(|cell| runs(cell, md_run).replace('|', "\\|").replace('\n', " "))
                        .collect::<Vec<_>>();
                    rows.push(format!("| {} |", cells.join(" | ")));
                    if rows.len() == 1 {
                        rows.push(format!("| {} |", vec!["---"; cells.len()].join(" | ")));
                    }
                }
                text = rows.join("\n");
            }
            "monospaced" => text = format!("```\n{}\n```", super::digest::text(b)),
            "image" | "file" => {
                text = format!(
                    "{}[{}]({})",
                    if style == "image" { "!" } else { "" },
                    s(&b["name"]),
                    link(names, b)
                )
            }
            _ => {
                let prefix = match style {
                    "title" => "# ",
                    "heading" => "## ",
                    "subheading" => "### ",
                    "quote" => "> ",
                    "bulleted" | "dashed" => "- ",
                    "numbered" => &format!("{}. ", numbers[&indent]),
                    "checklist" if flag(&b["checked"]) => "- [x] ",
                    "checklist" => "- [ ] ",
                    "divider" => "---",
                    _ => "",
                };
                text.insert_str(0, prefix);
                if style == "quote" {
                    text = text.replace('\n', "\n> ");
                }
            }
        }
        if is_list(style) {
            text.insert_str(0, &"    ".repeat(indent));
        } else if text.trim().is_empty() {
            continue;
        }
        let consecutive = (is_list(style) && (is_list(previous) || previous == "quote"))
            || (style == "quote" && previous == "quote");
        if !lines.is_empty() && !consecutive {
            lines.push(String::new());
        }
        lines.push(text);
        previous = style;
    }
    lines.join("\n")
}
fn html_run(r: &V) -> String {
    let mut text = escape(s(&r["text"])).replace('\n', "<br>");
    for (name, tag) in [
        ("monospaced", "code"),
        ("bold", "strong"),
        ("italic", "em"),
        ("underlined", "u"),
        ("strikethrough", "s"),
        ("highlight", "mark"),
    ] {
        if flag(&r[name]) {
            text = format!("<{tag}>{text}</{tag}>");
        }
    }
    let href = s(&r["link"]);
    if ["http:", "https:", "mailto:", "tel:"]
        .iter()
        .any(|p| href.starts_with(p))
    {
        text = format!("<a href=\"{}\">{text}</a>", escape(href));
    }
    text
}
fn html(title: &str, blocks: &V, names: &Names) -> String {
    let mut body = Vec::<String>::new();
    let mut group = String::new();
    for b in array(blocks) {
        let style = s(&b["style"]);
        let mut text = runs(&b["runs"], html_run);
        let indent = match b["indent"].as_f64() {
            Some(n) if n != 0. => format!(" style=\"margin-left:{:?}em\"", n * 1.6),
            _ => String::new(),
        };
        if is_list(style) {
            let tag = if style == "numbered" { "ol" } else { "ul" };
            let start = if tag == "ol" {
                format!(" start=\"{}\"", first(b))
            } else {
                String::new()
            };
            let check = if style == "checklist" {
                format!(
                    "<input type=\"checkbox\" disabled{}> ",
                    if flag(&b["checked"]) { " checked" } else { "" }
                )
            } else {
                String::new()
            };
            let key = format!("{tag}{indent}");
            if group != key {
                body.push(format!("<{key}{start}></{tag}>"));
                group = key;
            }
            let last = body.last_mut().unwrap();
            last.insert_str(
                last.len() - tag.len() - 3,
                &format!("<li>{check}{text}</li>"),
            );
            continue;
        }
        group.clear();
        body.push(match style {
            "table" => {
                let mut table = String::from("<table>");
                for (i, row) in array(&b["rows"]).iter().enumerate() {
                    let tag = if i == 0 { "th" } else { "td" };
                    table.push_str("<tr>");
                    for cell in array(row) {
                        table.push_str(&format!("<{tag}>{}</{tag}>", runs(cell, html_run)));
                    }
                    table.push_str("</tr>");
                }
                table + "</table>"
            }
            "image" | "file" => {
                let name = escape(s(&b["name"]));
                let href = escape(&link(names, b));
                if style == "image" {
                    format!("<p><img src=\"{href}\" alt=\"{name}\"></p>")
                } else {
                    format!("<p><a href=\"{href}\">{name}</a></p>")
                }
            }
            "divider" => "<hr>".into(),
            _ => {
                let tag = match style {
                    "title" => "h1",
                    "heading" => "h2",
                    "subheading" => "h3",
                    "quote" => "blockquote",
                    "monospaced" => "pre",
                    _ => "p",
                };
                if text.is_empty() {
                    text = "<br>".into();
                }
                format!("<{tag}{indent}>{text}</{tag}>")
            }
        });
    }
    let title = escape(title);
    let text = body.join("\n");
    format!(
        r#"<!doctype html>
<meta charset="utf-8"><title>{title}</title>
<style>body{{font:16px/1.55 "SF Pro Text",system-ui,sans-serif;max-width:44em;margin:3em auto;padding:0 1em}}img{{max-width:100%;border-radius:10px}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:.4em .7em;text-align:left}}blockquote{{margin:0;padding-left:1em;border-left:3px solid #ccc;color:#666}}pre{{background:#f3f3f4;padding:.6em 1em}}</style>
{text}
"#
    )
}
impl Store {
    pub fn templates(&self) -> Result<Vec<String>> {
        let folder = self.home.join("templates");
        if !folder.exists() {
            fs::create_dir(&folder)?;
            fs::write(folder.join("With details.md"),"---\ntitle: {{title}}\nfolder: {{folder}}\ntags: {{tags}}\ncreated: {{created}}\nmodified: {{modified}}\n---\n\n{{body}}\n")?;
        }
        let mut names = vec![];
        for entry in fs::read_dir(folder)? {
            let path = entry?.path();
            if path.extension().is_some_and(|v| v == "md") {
                names.push(path.file_stem().unwrap().to_string_lossy().to_string());
            }
        }
        names.sort();
        Ok(names)
    }
    pub fn export(&self, operation: &str, a: &V) -> Result<V> {
        let ids = array(&a["identifiers"]);
        if operation == "markdown" {
            let mut result = vec![];
            for id in ids {
                result.push(markdown(&self.blocks(s(id))?, &Names::new()));
            }
            return Ok(json!(result.join("\n\n")));
        }
        let mut folder = self.downloads.clone();
        if ids.len() > 1 {
            folder = free(&folder, "Notes")?;
            fs::create_dir(&folder)?;
        }
        let layout = if let Some(template) = a["template"].as_str().filter(|s| !s.is_empty()) {
            let name = Path::new(template)
                .file_name()
                .ok_or("Unknown template.")?
                .to_string_lossy();
            fs::read_to_string(self.home.join("templates").join(format!("{name}.md")))?
        } else {
            "{{body}}\n".into()
        };
        let mut output = folder.clone();
        for id in ids {
            let row = self.find(s(id))?;
            let blocks = self.blocks(s(id))?;
            let title = s(&row["title"]);
            let use_html = a["format"] == "html";
            let filename = format!(
                "{}.{}",
                if title.is_empty() { "Note" } else { title },
                if use_html { "html" } else { "md" }
            );
            let target = free(&folder, &filename)?;
            let mut names = Names::new();
            for b in array(&blocks) {
                let key = s(&b["file"]);
                if !matches!(s(&b["style"]), "image" | "file") || names.contains_key(key) {
                    continue;
                }
                if let Ok((info, path)) = self.file(key) {
                    let dir = folder.join(format!(
                        "{} files",
                        target.file_stem().unwrap().to_string_lossy()
                    ));
                    let beside = free(&dir, s(&info["name"]))?;
                    fs::copy(path, &beside)?;
                    names.insert(
                        key.into(),
                        beside.strip_prefix(&folder)?.to_string_lossy().to_string(),
                    );
                }
            }
            let text = if use_html {
                html(title, &blocks, &names)
            } else {
                static FIELD: LazyLock<Regex> =
                    LazyLock::new(|| Regex::new(r"\{\{(\w+)\}\}").unwrap());
                let date = |v: &V| -> Result<String> {
                    Ok(
                        glib::DateTime::from_unix_local(v.as_i64().unwrap_or_default() / 1000)?
                            .format("%Y-%m-%d %H:%M")?
                            .to_string(),
                    )
                };
                let values = json!({"title":title,"folder":row["folder"],"created":date(&row["created"])?,"modified":date(&row["modified"])?,"body":markdown(&blocks,&names),"tags":array(&row["tags"]).iter().map(s).collect::<Vec<_>>().join(", ")});
                FIELD
                    .replace_all(&layout, |caps: &regex::Captures| {
                        values[&caps[1]].as_str().unwrap_or(&caps[0]).to_string()
                    })
                    .into_owned()
            };
            fs::write(&target, text)?;
            if ids.len() == 1 {
                output = target;
            }
        }
        Ok(json!(output.file_name().and_then(|s| s.to_str())))
    }
}
