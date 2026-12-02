use anyhow::Result;
use clap::Parser;
use netseek::{Cli, Client};
use std::io;

fn main() -> Result<()> {
	Cli::parse().run(&Client::duckduckgo()?, io::stdout().lock())
}
