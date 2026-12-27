//! Materialize the list, inspector and search fields in one pass.
use super::{array, flag, s, search::fold, V};
use regex::Regex;
use serde_json::json;
use std::{collections::BTreeMap, sync::LazyLock};

static URL: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"https?://[^\s<>"]*[^\s<>".,;:!?'")\]}]"#).unwrap());
static TAG: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"#([\pL\pN_-]*[\pL\p{Nl}\p{No}][\pL\pN_-]*)").unwrap());
fn word(c: char) -> bool {
    c.is_alphanumeric() || c == '_'
}
fn boundary(text: &str, pos: usize) -> bool {
    !text[..pos]
        .chars()
        .next_back()
        .is_some_and(|c| word(c) || "&/#".contains(c))
}
fn inline(runs: &V) -> String {
    array(runs).iter().map(|r| s(&r["text"])).collect()
}
pub fn text(block: &V) -> String {
    if block["style"] == "table" {
        array(&block["rows"])
            .iter()
            .map(|row| array(row).iter().map(inline).collect::<Vec<_>>().join(" "))
            .collect::<Vec<_>>()
            .join("\n")
    } else {
        inline(&block["runs"])
    }
}
pub fn blank(blocks: &V) -> bool {
    array(blocks)
        .iter()
        .all(|b| !matches!(s(&b["style"]), "image" | "file" | "table") && text(b).trim().is_empty())
}
fn compact(t: &str) -> String {
    t.split_whitespace().collect::<Vec<_>>().join(" ")
}
fn words(t: &str) -> usize {
    let (mut total, mut within) = (0, false);
    for c in t.chars() {
        if matches!(c,'\u{3040}'..='\u{30ff}'|'\u{3400}'..='\u{9fff}'|'\u{f900}'..='\u{faff}') {
            total += 1;
            within = false;
        } else if c.is_whitespace() {
            within = false;
        } else if !within {
            total += 1;
            within = true;
        }
    }
    total
}

#[derive(Default)]
pub struct Digest {
    pub title: String,
    pub ftitle: String,
    pub folded: String,
    pub preview: String,
    pub thumb: Option<String>,
    pub words: usize,
    pub chars: usize,
    pub items: usize,
    pub done: usize,
    pub refs: BTreeMap<(&'static str, String), Option<String>>,
    pub outline: Vec<V>,
    pub links: Vec<V>,
    pub files: Vec<String>,
}
impl Digest {
    fn facet(&mut self, name: &str) {
        self.refs.insert(("has", name.into()), None);
    }
    fn runs(&mut self, plain: &mut String, runs: &V) {
        for run in array(runs) {
            let url = s(&run["link"]);
            if !url.is_empty() {
                self.links.push(json!({"url":url,"title":run["text"]}));
            }
            plain.push_str(if !url.is_empty() || flag(&run["monospaced"]) {
                " "
            } else {
                s(&run["text"])
            });
        }
    }
    fn scan(&mut self, b: &V) {
        let mut plain = String::new();
        if b["style"] == "table" {
            for row in array(&b["rows"]) {
                for cell in array(row) {
                    self.runs(&mut plain, cell);
                    plain.push(' ');
                }
            }
        } else {
            self.runs(&mut plain, &b["runs"]);
        }
        if plain.contains("http") {
            for url in URL.find_iter(&plain) {
                self.links
                    .push(json!({"url":url.as_str(),"title":url.as_str()}));
            }
            plain = URL.replace_all(&plain, " ").into_owned();
        }
        if plain.contains('#') {
            for cap in TAG.captures_iter(&plain) {
                if boundary(&plain, cap.get(0).unwrap().start()) {
                    self.refs
                        .entry(("tag", fold(&cap[1])))
                        .or_insert_with(|| Some(cap[1].to_string()));
                }
            }
        }
    }
    pub fn new(blocks: &V) -> Self {
        let mut d = Self::default();
        let mut body = vec![];
        for (index, b) in array(blocks).iter().enumerate() {
            let style = s(&b["style"]);
            let mut txt = text(b);
            match style {
                "image" | "file" => {
                    let id = s(&b["file"]);
                    d.files.push(id.into());
                    txt = s(&b["name"]).into();
                    let mime = s(&b["mime"]);
                    let kind = if style == "image" {
                        "image"
                    } else if mime == "application/pdf" {
                        "pdf"
                    } else {
                        mime.split('/')
                            .next()
                            .filter(|k| matches!(*k, "image" | "audio" | "video"))
                            .unwrap_or("other")
                    };
                    if kind == "image" && d.thumb.is_none() {
                        d.thumb = Some(id.into());
                    }
                    d.facet("attachment");
                    d.facet(kind);
                    d.refs.insert(("file", id.into()), None);
                }
                "table" => d.facet("table"),
                "checklist" => {
                    d.items += 1;
                    d.done += usize::from(flag(&b["checked"]));
                    d.facet("checklist");
                }
                _ => {}
            }
            if let Some(level) = ["title", "heading", "subheading"]
                .iter()
                .position(|v| *v == style)
            {
                if !txt.trim().is_empty() {
                    d.outline
                        .push(json!({"level":level+1,"text":compact(&txt),"blockIndex":index}));
                }
            }
            if style != "monospaced" {
                d.scan(b);
            }
            if d.title.is_empty() && !matches!(style, "image" | "file") {
                d.title = compact(&txt).chars().take(300).collect();
                body.push(txt.trim().chars().skip(300).collect());
            } else if style != "image" {
                body.push(txt);
            }
        }
        if !d.links.is_empty() {
            d.facet("link");
        }
        for link in &d.links {
            if let Some(id) = s(&link["url"]).strip_prefix("note:") {
                d.refs.insert(("link", id.into()), None);
            }
        }
        let body = body.join("\n");
        let body = body.trim();
        d.ftitle = fold(&d.title);
        d.folded = format!("{}\n{}", d.ftitle, fold(body));
        d.preview = compact(&body.chars().take(400).collect::<String>())
            .chars()
            .take(200)
            .collect();
        d.words = words(&d.title) + words(body);
        d.chars = d.title.chars().count() + body.chars().count();
        d
    }
}

pub fn edit_tag(blocks: &mut V, tag: &str, add: bool) {
    let Some(blocks) = blocks.as_array_mut() else {
        return;
    };
    if add {
        if let Some(last) = blocks.last_mut().filter(|b| b["style"] == "body") {
            let txt = text(last);
            let first = txt.trim().split(' ').next().unwrap_or("");
            if TAG.find(first).is_some_and(|m| m.as_str() == first) {
                if let Some(runs) = last["runs"].as_array_mut() {
                    runs.push(json!({"text":format!(" #{tag}")}));
                    return;
                }
            }
        }
        blocks.push(json!({"style":"body","runs":[{"text":format!("#{tag}")}]}));
    } else {
        let Ok(pattern) = Regex::new(&format!("(?i)#{}", regex::escape(tag))) else {
            return;
        };
        for block in blocks {
            let mono = block["style"] == "monospaced";
            let Some(runs) = block["runs"].as_array_mut() else {
                continue;
            };
            for run in runs.iter_mut() {
                if mono || !s(&run["link"]).is_empty() || flag(&run["monospaced"]) {
                    continue;
                }
                let txt = s(&run["text"]);
                let mut result = String::new();
                let mut from = 0;
                for found in pattern.find_iter(txt) {
                    if !boundary(txt, found.start())
                        || txt[found.end()..]
                            .chars()
                            .next()
                            .is_some_and(|c| word(c) || c == '-')
                    {
                        continue;
                    }
                    let left = &txt[from..found.start()];
                    result.push_str(left.strip_suffix(char::is_whitespace).unwrap_or(left));
                    from = found.end();
                }
                result.push_str(&txt[from..]);
                run["text"] = json!(result);
            }
            runs.retain(|r| !s(&r["text"]).is_empty());
        }
    }
}
