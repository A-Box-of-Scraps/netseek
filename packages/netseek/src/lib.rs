#![doc = include_str!("../README.md")]
mod cli;
mod ddg;
mod output;
mod search;

pub use cli::Cli;
pub use ddg::Client;
