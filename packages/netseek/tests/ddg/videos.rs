use super::seconds;
use proptest::prelude::*;

const RADIX: u64 = 60;

proptest! {
	#[test]
	fn duration_labels_round_trip(total in any::<u64>()) {
		let minutes: u64 = total / RADIX;
		let remainder: u64 = total % RADIX;
		let short: String = format!("{minutes}:{remainder:02}");
		let long: String = format!("{}:{:02}:{remainder:02}", minutes / RADIX, minutes % RADIX);

		assert_eq!(seconds(&short), Some(total));
		assert_eq!(seconds(&long), Some(total));
	}
}
