use super::media::MediaRow;
use crate::search::{Metadata, Record, Since};
use chrono::{DateTime, NaiveDateTime, Utc};
use serde::Deserialize;

#[derive(Deserialize)]
pub(super) struct Video {
	title: Option<String>,
	content: Option<String>,
	description: Option<String>,
	duration: Option<String>,
	images: Option<Thumbnails>,
	published: Option<String>,
}

#[derive(Deserialize)]
struct Thumbnails {
	medium: Option<String>,
	large: Option<String>,
	small: Option<String>,
}

impl MediaRow for Video {
	const KIND: &str = "videos";
	const PATH: &str = "v.js";
	const STRIDE: u64 = 60;

	fn has_result_data(&self) -> bool {
		let has_content: bool = self.title.is_some() || self.content.is_some() || self.description.is_some();
		has_content || self.duration.is_some() || self.images.is_some() || self.published.is_some()
	}

	fn time_filter(since: Since) -> (&'static str, String) {
		("f", format!("publishedAfter:{}", since.code()))
	}

	fn published(&self) -> Option<DateTime<Utc>> {
		let timestamp: &str = self.published.as_deref()?;
		if let Ok(date) = DateTime::parse_from_rfc3339(timestamp) {
			return Some(date.to_utc());
		}
		NaiveDateTime::parse_from_str(timestamp, "%Y-%m-%dT%H:%M:%S%.f")
			.ok()
			.map(|date| date.and_utc())
	}

	fn into_record(self) -> Record {
		let duration_seconds: Option<u64> = self.duration.as_deref().and_then(seconds);
		let thumbnail_url: Option<String> = self
			.images
			.and_then(|images| images.medium.or(images.large).or(images.small));
		Record {
			title: self.title,
			url: self.content,
			snippet: self.description,
			metadata: Metadata::Video {
				duration_seconds,
				thumbnail_url,
			},
		}
	}
}

fn seconds(label: &str) -> Option<u64> {
	const RADIX: u64 = 60;
	let fields: Vec<&str> = label.split(':').collect();
	const MIN_FIELDS: usize = 2;
	const MAX_FIELDS: usize = 3;
	if !(MIN_FIELDS..=MAX_FIELDS).contains(&fields.len()) {
		return None;
	}
	let mut total: u64 = fields[0].parse().ok()?;
	for field in &fields[1..] {
		let part: u64 = field.parse().ok()?;
		if part >= RADIX {
			return None;
		}
		total = total.checked_mul(RADIX)?.checked_add(part)?;
	}
	Some(total)
}

#[cfg(test)]
#[path = "../../tests/ddg/videos.rs"]
mod tests;
