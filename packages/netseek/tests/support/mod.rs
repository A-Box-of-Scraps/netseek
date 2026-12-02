use anyhow::{Context, Result};
use clap::Parser;
use netseek::{Cli, Client};
use std::iter;
use std::thread::{self, JoinHandle};
use std::time::Duration;
use tiny_http::{Request, Response, Server};

pub(super) const OK: u16 = 200;
pub(super) const ACCEPTED: u16 = 202;
pub(super) const TOKEN_PAGE: &str = r#"<script>var vqd="4-123";</script>"#;
pub(super) const QUERY: &str = "Linux kernel";

pub(super) struct Run {
	pub(super) output: String,
	pub(super) requests: Vec<String>,
	pub(super) origin: String,
}

pub(super) fn exchange(args: &[&str], responses: &[(u16, &str)]) -> Result<Run> {
	let server: Server = Server::http("127.0.0.1:0").map_err(anyhow::Error::from_boxed)?;
	let origin: String = format!("http://{}/", server.server_addr());
	let client: Client = Client::with_endpoints(&format!("{origin}html"), &origin)?;
	let replies: Vec<(u16, String)> = responses
		.iter()
		.map(|(code, body)| (*code, (*body).to_owned()))
		.collect();
	let worker: JoinHandle<Result<Vec<String>>> = thread::spawn(move || {
		let mut requests: Vec<String> = Vec::new();
		for (status, body) in replies {
			const WAIT_SECONDS: u64 = 3;
			let mut request: Request = server
				.recv_timeout(Duration::from_secs(WAIT_SECONDS))?
				.context("expected HTTP request")?;
			let mut payload = String::new();
			request.as_reader().read_to_string(&mut payload)?;
			requests.push(format!("{} {} {payload}", request.method(), request.url()));
			request.respond(Response::from_string(body).with_status_code(status))?;
		}
		Ok(requests)
	});
	let cli: Cli = Cli::try_parse_from(iter::once("netseek").chain(args.iter().copied()))?;
	let mut stdout: Vec<u8> = Vec::new();
	let outcome: Result<()> = cli.run(&client, &mut stdout);
	let requests: Vec<String> = worker.join().expect("server thread panicked")?;
	outcome?;
	Ok(Run {
		output: String::from_utf8(stdout)?,
		requests,
		origin,
	})
}
