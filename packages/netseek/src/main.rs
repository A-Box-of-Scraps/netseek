use anyhow::Result;
use clap::Parser;
use netseek::{Cli, Client};
use std::io;

fn main() -> Result<()> {
	let cli: Cli = Cli::parse();
	let client: Client = cli.client()?;
	cli.run(&client, io::stdout().lock())
}
