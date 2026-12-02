//! Keep the single-thread runtime: the pinned registry requires it.
#[tokio::main(flavor = "current_thread")]
async fn main() -> std::process::ExitCode {
    koinon_pylon_server::run_from_environment().await
}
