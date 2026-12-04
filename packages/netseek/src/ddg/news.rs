use super::media::MediaRow;
use crate::search::{Metadata, Record, Since};
use chrono::{DateTime, Utc};
use serde::Deserialize;

#[derive(Deserialize)]
pub(super) struct Article {
	title: Option<String>,
	url: Option<String>,
	excerpt: Option<String>,
	source: Option<String>,
	date: Option<i64>,
}

impl MediaRow for Article {
	const KIND: &str = "news";
	const PATH: &str = "news.js";
	const STRIDE: u64 = 30;

	fn has_result_data(&self) -> bool {
		let has_content: bool = self.title.is_some() || self.url.is_some() || self.excerpt.is_some();
		has_content || self.source.is_some() || self.date.is_some()
	}

	fn time_filter(since: Since) -> (&'static str, String) {
		("df", since.code().to_owned())
	}

	fn published(&self) -> Option<DateTime<Utc>> {
		DateTime::from_timestamp_secs(self.date?)
	}

	fn into_record(self) -> Record {
		let published_at: Option<DateTime<Utc>> = self.published();
		Record {
			title: self.title,
			url: self.url,
			snippet: self.excerpt,
			metadata: Metadata::News {
				publisher: self.source,
				published_at,
			},
		}
	}
}
