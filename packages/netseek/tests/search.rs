mod support;

use anyhow::Result;
use chrono::{Days, Utc};
use serde_json::{Value, json};
use support::{ACCEPTED, OK, QUERY, Run, TOKEN_PAGE, exchange};

const WEB: &str = include_str!("fixtures/web.html");
const VIDEOS: &str = include_str!("fixtures/videos.json");
const JSON: &str = "--json";
const OFFSET: &str = "--offset";
const PAGE: &str = "--page";
const SINCE: &str = "--since";
const RESULTS: &str = "results";
const NEXT: &str = "next_url";
const EMPTY: &str = r#"<div class="no-results">No matches</div>"#;

#[test]
fn web_post_renders_only_organic_results() -> Result<()> {
	let run: Run = exchange(
		&["--safe", "moderate", "--region", "de-de", SINCE, "year", QUERY],
		&[(OK, WEB)],
	)?;
	assert_eq!(run.requests, ["POST /html q=Linux+kernel&kl=de-de&kp=-1&df=y"]);
	assert_eq!(
		run.output,
		"title: First & best\nurl: https://example.org/a\nsnippet: Text with inline markup.\n\ntitle: Second\nurl: https://example.org/b\nsnippet:\n"
	);
	Ok(())
}

#[test]
fn empty_web_search_is_not_a_provider_failure() -> Result<()> {
	let run: Run = exchange(&[QUERY], &[(OK, EMPTY)])?;
	assert_eq!(run.output, "");
	assert_eq!(run.requests, ["POST /html q=Linux+kernel"]);
	Ok(())
}

#[test]
fn media_paging_and_filtering_precede_output_slicing() -> Result<()> {
	let now: i64 = Utc::now().timestamp();
	let body: String = json!({"results":[{"date":0},{"title":"Undated"},{"date":now},{"title":"Headline","date":now,"source":"Journal"},{"date":now}], "next":"news.js?s=90"}).to_string();
	let run: Run = exchange(
		&[
			JSON, "news", QUERY, PAGE, "3", SINCE, "day", "--region", "us-en", "--safe", "off", OFFSET, "1", "--limit",
			"1",
		],
		&[(ACCEPTED, TOKEN_PAGE), (OK, &body)],
	)?;
	assert_eq!(
		run.requests,
		[
			"GET /?q=Linux+kernel ",
			"GET /news.js?q=Linux+kernel&o=json&vqd=4-123&l=us-en&p=-2&df=d&s=60 "
		]
	);
	let result: Value = serde_json::from_str(&run.output)?;
	let rows: &Vec<Value> = result[RESULTS].as_array().expect("results array");
	assert_eq!(rows.len(), 1);
	assert_eq!(rows[0]["publisher"], "Journal");
	assert_eq!(rows[0]["title"], "Headline");
	assert!(rows[0]["published_at"].is_string());
	assert_eq!(rows[0]["snippet"], Value::Null);
	assert_eq!(result[NEXT], format!("{}news.js?s=90", run.origin));
	Ok(())
}

#[test]
fn video_metadata_and_rolling_time_filter() -> Result<()> {
	let stamp: String = (Utc::now() - Days::new(1))
		.naive_utc()
		.format("%Y-%m-%dT%H:%M:%S%.f")
		.to_string();
	let body: String = VIDEOS.replace("RECENT", &stamp);
	let run: Run = exchange(
		&["videos", QUERY, SINCE, "week", PAGE, "2", "--safe", "strict"],
		&[(OK, TOKEN_PAGE), (OK, &body)],
	)?;
	assert!(run.requests[1].contains("p=1&f=publishedAfter%3Aw&s=60"));
	assert_eq!(
		run.output,
		"title: A talk\nurl: https://example.org/watch\nsnippet: Part one\nduration_seconds: 3723\nthumbnail_url: https://example.org/thumb\n"
	);
	Ok(())
}

#[test]
fn exhausted_batch_keeps_next_link_and_never_fetches_it() -> Result<()> {
	let run: Run = exchange(
		&["videos", QUERY, JSON, OFFSET, "100"],
		&[(OK, TOKEN_PAGE), (OK, VIDEOS)],
	)?;
	let result: Value = serde_json::from_str(&run.output)?;
	assert_eq!(
		result,
		json!({"results":[], "next_url":format!("{}v.js?s=120",run.origin)})
	);
	assert_eq!(run.requests[1], "GET /v.js?q=Linux+kernel&o=json&vqd=4-123 ");
	Ok(())
}

#[test]
fn missing_news_fields_are_null_and_foreign_continuation_is_unusable() -> Result<()> {
	let run: Run = exchange(
		&["news", QUERY, JSON],
		&[
			(OK, TOKEN_PAGE),
			(OK, r#"{"results":[{"title":"Hi"}],"next":"https://other.invalid/"}"#),
		],
	)?;
	assert_eq!(
		serde_json::from_str::<Value>(&run.output)?,
		json!({"next_url":null,"results":[{"title":"Hi","url":null,"snippet":null,"published_at":null,"publisher":null}]})
	);
	Ok(())
}

#[test]
fn failures_do_not_masquerade_as_empty_results() {
	const UNRECOGNIZED: &str = "unrecognized";
	const RATE_LIMIT: u16 = 429;
	for (status, body, expected) in [
		(RATE_LIMIT, "", "429"),
		(ACCEPTED, r#"{"challenge":true}"#, "challenge"),
		(OK, "not a search page", UNRECOGNIZED),
		(OK, r#"<form id="challenge-form">"#, "challenged"),
	] {
		let err: anyhow::Error = exchange(&[QUERY], &[(status, body)])
			.err()
			.expect("expected provider error");
		assert!(format!("{err:#}").contains(expected), "{err:#}");
	}
	for (body, expected) in [
		(r#"{"response_type":"unknown"}"#, UNRECOGNIZED),
		("not json", UNRECOGNIZED),
	] {
		let err: anyhow::Error = exchange(&["news", QUERY], &[(OK, TOKEN_PAGE), (OK, body)])
			.err()
			.expect("expected schema error");
		assert!(format!("{err:#}").contains(expected));
	}
	let err: anyhow::Error = exchange(&["videos", QUERY], &[(OK, "missing token")])
		.err()
		.expect("expected token error");
	assert!(format!("{err:#}").contains("query token"));
}

#[test]
fn default_limit_caps_only_the_selected_batch() -> Result<()> {
	const DEFAULT_LIMIT: usize = 10;
	let body: String =
		json!({"response_type":"news","results":vec![json!({"title":"article"}); DEFAULT_LIMIT + 1]}).to_string();
	let run: Run = exchange(&["news", QUERY, JSON], &[(OK, TOKEN_PAGE), (OK, &body)])?;
	let result: Value = serde_json::from_str(&run.output)?;
	assert_eq!(
		result[RESULTS].as_array().expect("expected articles").len(),
		DEFAULT_LIMIT
	);
	Ok(())
}

#[test]
fn explicit_filters_must_not_silently_disappear() {
	let error: anyhow::Error = exchange(&[QUERY, SINCE, "day"], &[(OK, WEB)])
		.err()
		.expect("provider returned a different time filter");
	assert!(error.to_string().contains("time filter"));
	let error: anyhow::Error = exchange(
		&["news", QUERY],
		&[(OK, TOKEN_PAGE), (OK, r#"{"response_type":"error","results":[]}"#)],
	)
	.err()
	.expect("provider error is not an empty batch");
	assert!(error.to_string().contains("response type"));
}

#[test]
fn double_dash_searches_for_a_literal_command_name() -> Result<()> {
	let run: Run = exchange(&["--", "news"], &[(OK, EMPTY)])?;
	assert_eq!(run.requests, ["POST /html q=news"]);
	Ok(())
}

#[test]
fn unrecognized_media_rows_are_not_empty_searches() -> Result<()> {
	for mode in ["news", "videos"] {
		for filter in [&[][..], &[SINCE, "day"][..]] {
			let mut args: Vec<&str> = vec![mode, QUERY];
			args.extend_from_slice(filter);
			let err: anyhow::Error = exchange(
				&args,
				&[(OK, TOKEN_PAGE), (OK, r#"{"results":[{"headline":"Example"}]}"#)],
			)
			.err()
			.expect("expected schema error");
			assert!(err.to_string().contains("result rows"));
			let empty: Run = exchange(&args, &[(OK, TOKEN_PAGE), (OK, r#"{"results":[]}"#)])?;
			assert!(empty.output.is_empty());
		}
	}
	Ok(())
}
