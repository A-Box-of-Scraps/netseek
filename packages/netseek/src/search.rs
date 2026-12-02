use chrono::{DateTime, Days, Months, Utc};
use clap::ValueEnum;
use serde::Serialize;
use std::num::NonZeroU32;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum Mode {
	Web,
	News,
	Videos,
}

#[derive(Clone, Copy, PartialEq, Eq, ValueEnum)]
pub(crate) enum Since {
	Day,
	Week,
	Month,
	Year,
}

impl Since {
	pub(crate) fn code(self) -> &'static str {
		match self {
			Self::Day => "d",
			Self::Week => "w",
			Self::Month => "m",
			Self::Year => "y",
		}
	}

	pub(crate) fn cutoff(self, now: DateTime<Utc>) -> DateTime<Utc> {
		const WEEK_DAYS: u64 = 7;
		const YEAR_MONTHS: u32 = 12;
		match self {
			Self::Day => now - Days::new(1),
			Self::Week => now - Days::new(WEEK_DAYS),
			Self::Month => now - Months::new(1),
			Self::Year => now - Months::new(YEAR_MONTHS),
		}
	}
}

#[derive(Clone, Copy, ValueEnum)]
pub(crate) enum Safe {
	Strict,
	Moderate,
	Off,
}

impl Safe {
	pub(crate) fn code(self) -> &'static str {
		match self {
			Self::Strict => "1",
			Self::Moderate => "-1",
			Self::Off => "-2",
		}
	}
}

pub(crate) struct Request {
	pub(crate) mode: Mode,
	pub(crate) query: String,
	pub(crate) page: NonZeroU32,
	pub(crate) region: Option<String>,
	pub(crate) safe: Option<Safe>,
	pub(crate) since: Option<Since>,
}

#[derive(Serialize)]
pub(crate) struct Batch {
	pub(crate) results: Vec<Record>,
	pub(crate) next_url: Option<String>,
}

#[derive(Serialize)]
pub(crate) struct Record {
	pub(crate) title: Option<String>,
	pub(crate) url: Option<String>,
	pub(crate) snippet: Option<String>,
	#[serde(flatten)]
	pub(crate) metadata: Metadata,
}

#[derive(Serialize)]
#[serde(untagged)]
pub(crate) enum Metadata {
	Web {},
	News {
		publisher: Option<String>,
		published_at: Option<DateTime<Utc>>,
	},
	Video {
		duration_seconds: Option<u64>,
		thumbnail_url: Option<String>,
	},
}
