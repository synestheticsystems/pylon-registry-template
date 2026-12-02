//! Call the internal gateway; JSON request bodies come from stdin.
use std::io::Read;
#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 2 || !args[1].starts_with("/api/") || args[1].contains(['?', '#']) {
        return Err("usage: requester GET|POST|DELETE /api/path (JSON on stdin for POST)".into());
    }
    let method = match args[0].as_str() {
        "GET" => reqwest::Method::GET,
        "POST" => reqwest::Method::POST,
        "DELETE" => reqwest::Method::DELETE,
        _ => return Err("method must be GET, POST or DELETE".into()),
    };
    let base = std::env::var("PYLON_API_URL").unwrap_or_else(|_| "http://127.0.0.1:8081".into());
    let url = format!("{}{}", base.trim_end_matches('/'), args[1]);
    let client = reqwest::Client::builder().redirect(reqwest::redirect::Policy::none()).build()?;
    let mut request = client.request(method.clone(), url);
    if let Ok(token) = std::env::var("PYLON_TOKEN") { request = request.bearer_auth(token); }
    if method == reqwest::Method::POST {
        let mut body = String::new();
        std::io::stdin().read_to_string(&mut body)?;
        request = request.json(&serde_json::from_str::<serde_json::Value>(&body)?);
    }
    let response = request.send().await?;
    let status = response.status();
    let body = response.text().await?;
    if !status.is_success() { return Err(format!("{status}: {body}").into()); }
    println!("{body}");
    Ok(())
}
