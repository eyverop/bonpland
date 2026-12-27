mod digest;
mod documents;
mod export;
mod search;
mod store;
use serde_json::Value as V;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
fn s(value: &V) -> &str {
    value.as_str().unwrap_or_default()
}
fn flag(value: &V) -> bool {
    value
        .as_bool()
        .unwrap_or_else(|| value.as_i64().is_some_and(|i| i != 0) || !s(value).is_empty())
}
fn array(value: &V) -> &[V] {
    value.as_array().map(Vec::as_slice).unwrap_or_default()
}

mod app;
#[cfg(feature = "test-driver")]
mod driver;
fn main() -> glib::ExitCode {
    #[cfg(feature = "test-driver")]
    if let Some(mode) = std::env::args()
        .nth(1)
        .filter(|s| s == "--test-store" || s == "--test-kill")
    {
        return match driver::store(&mode) {
            Ok(()) => glib::ExitCode::SUCCESS,
            Err(e) => {
                eprintln!("{e}");
                glib::ExitCode::FAILURE
            }
        };
    }
    app::run()
}
