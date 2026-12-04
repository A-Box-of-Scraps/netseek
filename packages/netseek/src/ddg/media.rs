use super::Client;
use crate::search::{Batch, Record, Request, Since};
use anyhow::{Context, Result, ensure};
use chrono::{DateTime, Utc};
use serde::Deserialize;
use serde::de::DeserializeOwned;
use ureq::{Body, http::Response};
use url::{Url, UrlQuery, form_urlencoded::Serializer};

#[derive(Deserialize)]
struct Envelope<T> {
	response_type: Option<String>,
	results: Vec<T>,
	next: Option<String>,
}

pub(super) trait MediaRow: DeserializeOwned {
	const KIND: &str;
	const PATH: &str;
	const STRIDE: u64;
	fn has_result_data(&self) -> bool;
	fn time_filter(since: Since) -> (&'static str, String);
	fn published(&self) -> Option<DateTime<Utc>>;
	fn into_record(self) -> Record;
}

impl Client {
	pub(super) fn media<T: MediaRow>(&self, request: &Request) -> Result<Batch> {
		let token: String = self.token(&request.query)?;
		let url: Url = media_url::<T>(&self.origin, request, &token)?;
		let response: Response<Body> = self
			.agent
			.get(url.as_str())
			.header("Referer", self.origin.as_str())
			.call()
			.context("DuckDuckGo media request failed")?;
		let body: String = super::read_response(response).context("could not load DuckDuckGo media results")?;
		let response: Envelope<T> = serde_json::from_str(&body).context("unrecognized DuckDuckGo media results")?;
		if let Some(kind) = &response.response_type {
			ensure!(
				kind == T::KIND,
				"unexpected DuckDuckGo response type for {} search",
				T::KIND
			);
		}
		ensure!(
			response.results.is_empty() || response.results.iter().any(T::has_result_data),
			"unrecognized DuckDuckGo {} result rows",
			T::KIND
		);
		let now: DateTime<Utc> = Utc::now();
		let cutoff: Option<DateTime<Utc>> = request.since.map(|since| since.cutoff(now));
		let results: Vec<Record> = response
			.results
			.into_iter()
			.filter(|row| cutoff.is_none_or(|start| row.published().is_some_and(|date| (start..=now).contains(&date))))
			.map(T::into_record)
			.collect();
		let next_url: Option<String> = response
			.next
			.filter(|href| !href.trim().is_empty())
			.and_then(|href| self.origin.join(&href).ok())
			.filter(|link| link.origin() == self.origin.origin())
			.map(String::from);
		Ok(Batch { results, next_url })
	}
}

fn media_url<T: MediaRow>(origin: &Url, request: &Request, token: &str) -> Result<Url> {
	let mut url: Url = origin.join(T::PATH)?;
	let mut params: Serializer<'_, UrlQuery<'_>> = url.query_pairs_mut();
	params
		.append_pair("q", &request.query)
		.append_pair("o", "json")
		.append_pair("vqd", token);
	if let Some(region) = &request.region {
		params.append_pair("l", region);
	}
	if let Some(safe) = request.safe {
		params.append_pair("p", safe.code());
	}
	if let Some(since) = request.since {
		let (name, value): (&str, String) = T::time_filter(since);
		params.append_pair(name, &value);
	}
	if request.page.get() > 1 {
		let offset: u64 = u64::from(request.page.get() - 1) * T::STRIDE;
		params.append_pair("s", &offset.to_string());
	}

	drop(params);
	Ok(url)
}
