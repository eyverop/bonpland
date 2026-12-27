//! The Notes query language. SQL fragments are fixed here; all user values are bound.
use super::{Result, V};
use glib::{DateTime, NormalizeMode, Unichar};
use regex::Regex;
use serde_json::json;
use std::sync::LazyLock;

pub fn fold(text: &str) -> String {
    if text.is_ascii() {
        return text.to_ascii_lowercase();
    }
    text.split('\0')
        .map(|part| {
            glib::normalize(glib::casefold(part), NormalizeMode::All)
                .chars()
                .filter(|c| c.combining_class() == 0)
                .collect::<String>()
        })
        .collect::<Vec<_>>()
        .join("\0")
}

const DATE: &str = "Dates look like 2026, 2026-09 or 2026-09-01.";
const INCOMPLETE: &str = "This search is not complete.";
pub fn period(s: &str) -> Result<(i64, i64)> {
    let parts: Vec<_> = s.split('-').collect();
    if parts.len() > 3
        || parts[0].len() != 4
        || parts.iter().any(|s| !s.bytes().all(|b| b.is_ascii_digit()))
    {
        return Err(DATE.into());
    }
    let mut date = [1; 3];
    for (i, part) in parts.iter().enumerate() {
        date[i] = part.parse().map_err(|_| DATE)?;
    }
    let start = DateTime::from_local(date[0], date[1], date[2], 0, 0, 0.).map_err(|_| DATE)?;
    let end = match parts.len() {
        1 => start.add_years(1),
        2 => start.add_months(1),
        _ => start.add_days(1),
    }
    .map_err(|_| DATE)?;
    Ok((start.to_unix() * 1000, end.to_unix() * 1000))
}

fn unquote(s: &str) -> String {
    let Some(rest) = s.strip_prefix('"') else {
        return s.to_string();
    };
    let mut chars = rest.strip_suffix('"').unwrap_or(rest).chars().peekable();
    let mut output = String::new();
    while let Some(mut c) = chars.next() {
        if c == '\\' && matches!(chars.peek(), Some('"' | '\\')) {
            c = chars.next().unwrap();
        }
        output.push(c);
    }
    output
}

fn term(word: &str, values: &mut Vec<V>) -> Result<String> {
    let (key, raw) = word.split_once(':').unwrap_or(("", ""));
    let field = key.to_ascii_lowercase();
    if word.eq_ignore_ascii_case("pinned") {
        return Ok("n.pinned".into());
    }
    if matches!(&*field, "created" | "modified" | "words") {
        let sign = [">=", "<=", ">", "<", "="]
            .into_iter()
            .find(|p| raw.starts_with(p))
            .unwrap_or("");
        let value = unquote(raw[sign.len()..].trim());
        if field == "words" {
            if value.is_empty() || !value.bytes().all(|b| b.is_ascii_digit()) {
                return Err("words: needs a number.".into());
            }
            values.push(json!(value
                .parse::<i64>()
                .map_err(|_| "words: needs a number.")?));
            return Ok(format!(
                "n.words {} ?",
                if sign.is_empty() { "=" } else { sign }
            ));
        }
        let (start, end) = period(&value)?;
        let (cmp, bound) = match sign {
            ">" => (">=", end),
            ">=" => (">=", start),
            "<" => ("<", start),
            "<=" => ("<", end),
            _ => {
                values.extend([json!(start), json!(end)]);
                return Ok(format!("n.{field} >= ? AND n.{field} < ?"));
            }
        };
        values.push(json!(bound));
        return Ok(format!("n.{field} {cmp} ?"));
    }
    let value = unquote(raw);
    let lower = value.to_ascii_lowercase();
    let (sql, param) = match field.as_str() {
        "title" => ("instr(n.ftitle, ?) > 0", fold(&value)),
        "body" => (
            "instr(substr(n.folded, length(n.ftitle) + 1), ?) > 0",
            fold(&value),
        ),
        "text" => ("instr(n.folded, ?) > 0", fold(&value)),
        "folder" => (
            "n.folder IN (SELECT id FROM folders WHERE fold(name) = ?)",
            fold(&value),
        ),
        "tag" => (
            "n.id IN (SELECT note FROM refs WHERE kind = 'tag' AND value = ?)",
            fold(value.trim_start_matches('#')),
        ),
        "has" => {
            if !matches!(
                lower.as_str(),
                "link" | "attachment" | "checklist" | "image" | "video" | "audio" | "pdf" | "table"
            ) {
                return Err(
                    "has: takes link, attachment, checklist, image, video, audio, pdf or table."
                        .into(),
                );
            }
            (
                "n.id IN (SELECT note FROM refs WHERE kind = 'has' AND value = ?)",
                lower,
            )
        }
        "checklist" if lower == "open" => return Ok("n.items > n.done".into()),
        "checklist" if lower == "done" => return Ok("n.items > 0 AND n.items = n.done".into()),
        "pinned" if lower == "true" => return Ok("n.pinned = 1".into()),
        "pinned" if lower == "false" => return Ok("n.pinned = 0".into()),
        _ => ("instr(n.folded, ?) > 0", fold(&unquote(word))),
    };
    values.push(json!(param));
    Ok(sql.into())
}

struct Parser<'a> {
    tokens: &'a [&'a str],
    values: Vec<V>,
}
impl Parser<'_> {
    fn take(&mut self, word: &str) -> bool {
        if self
            .tokens
            .first()
            .is_some_and(|s| s.eq_ignore_ascii_case(word))
        {
            self.tokens = &self.tokens[1..];
            true
        } else {
            false
        }
    }
    fn either(&mut self, depth: usize) -> Result<String> {
        let mut parts = vec![self.both(depth)?];
        while self.take("OR") {
            parts.push(self.both(depth)?);
        }
        if parts.len() == 1 {
            Ok(parts.pop().unwrap())
        } else {
            Ok(format!("({})", parts.join(" OR ")))
        }
    }
    fn both(&mut self, depth: usize) -> Result<String> {
        let mut parts = vec![self.one(depth)?];
        while self
            .tokens
            .first()
            .is_some_and(|s| *s != ")" && !s.eq_ignore_ascii_case("OR"))
        {
            self.take("AND");
            parts.push(self.one(depth)?);
        }
        Ok(parts.join(" AND "))
    }
    fn one(&mut self, depth: usize) -> Result<String> {
        if depth > 64
            || self.tokens.is_empty()
            || self.take("AND")
            || self.take("OR")
            || self.take(")")
        {
            return Err(INCOMPLETE.into());
        }
        if self.take("NOT") {
            return Ok(format!("NOT {}", self.one(depth + 1)?));
        }
        let sql = if self.take("(") {
            let sql = self.either(depth + 1)?;
            self.take(")"); // The user may still be typing.
            sql
        } else {
            let word = self.tokens[0];
            self.tokens = &self.tokens[1..];
            term(word, &mut self.values)?
        };
        Ok(format!("({sql})"))
    }
}
pub fn compile(query: &str) -> Result<(String, Vec<V>)> {
    static WORD: LazyLock<Regex> = LazyLock::new(|| {
        Regex::new(r#"^(?:[()]|(?:[\w]+:)?(?:[<>]=?|=)?"(?:\\.|[^"\\])*"?|[^\s()"]+)"#).unwrap()
    });
    let mut left = query.trim();
    let mut tokens = Vec::new();
    while !left.is_empty() {
        if let Some(rest) = left.strip_prefix('-').filter(|s| {
            s.chars()
                .next()
                .is_some_and(|c| !c.is_whitespace() && c != ')')
        }) {
            tokens.push("NOT");
            left = rest;
        } else {
            let token = WORD.find(left).ok_or(INCOMPLETE)?;
            tokens.push(token.as_str());
            left = left[token.end()..].trim_start();
        }
        if tokens.len() > 256 {
            return Err("This search is too long.".into());
        }
    }
    let mut parser = Parser {
        tokens: &tokens,
        values: vec![],
    };
    let sql = if tokens.is_empty() {
        "1".to_string()
    } else {
        parser.either(0)?
    };
    if !parser.tokens.is_empty() {
        return Err(INCOMPLETE.into());
    }
    Ok((sql, parser.values))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn accents_and_compatibility() {
        assert_eq!(fold("Ｃanción Straße ﬁ"), "cancion strasse fi");
        assert_eq!(
            compile("folder:\"Work Notes\" -pinned").unwrap().1,
            vec![json!("work notes")]
        );
    }
}
