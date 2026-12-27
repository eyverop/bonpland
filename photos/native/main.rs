#[cfg(target_os = "linux")]
mod app;
#[cfg(all(target_os = "linux", feature = "test-driver"))]
mod driver;

#[cfg(target_os = "linux")]
fn main() -> glib::ExitCode {
    app::run()
}
#[cfg(not(target_os = "linux"))]
fn main() {}
