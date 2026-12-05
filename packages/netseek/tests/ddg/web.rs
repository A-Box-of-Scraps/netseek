use super::destination;
use proptest::prelude::*;
use url::Url;

proptest! {
	#[test]
	fn redirect_preserves_encoded_destination(query in ".{0,80}") {
		let mut target: Url = Url::parse("https://example.org/path#fragment").unwrap();
		target.query_pairs_mut().append_pair("q", &query).append_pair("literal", "+%&");
		let base: Url = Url::parse("https://duckduckgo.com/").unwrap();
		let mut redirect: Url = base.join("/l/").unwrap();
		redirect.query_pairs_mut().append_pair("uddg", target.as_str());

		let resolved: Option<String> = destination(&base, redirect.as_str());
		assert_eq!(resolved.as_deref(), Some(target.as_str()));
	}
}
