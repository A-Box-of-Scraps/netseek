use std::process::{Command, Output};

#[test]
fn reports_package_version() {
	let output: Output = Command::new(env!("CARGO_BIN_EXE_netseek"))
		.arg("--version")
		.output()
		.expect("failed to run netseek");

	assert!(output.status.success(), "{output:?}");
	assert_eq!(
		output.stdout,
		concat!("netseek ", env!("CARGO_PKG_VERSION"), "\n").as_bytes()
	);
	assert!(output.stderr.is_empty(), "{output:?}");
}

#[test]
fn rejects_invalid_requests_before_search() {
	for args in [
		&["news", "topic", "--since", "year"][..],
		&["videos", "--since", "year", "topic"],
		&["--page", "2", "topic"],
		&["--page", "0", "topic"],
		&["--limit", "101", "topic"],
		&["--limit", "0", "topic"],
		&["--region", "unknown", "topic"],
		&["--safe", "invalid", "topic"],
		&[" "],
		&["--json"],
	] {
		let output: Output = Command::new(env!("CARGO_BIN_EXE_netseek"))
			.args(args)
			.output()
			.expect("failed to run netseek");
		assert!(!output.status.success(), "{args:?}");
		assert!(output.stdout.is_empty(), "{args:?}");
		assert!(!output.stderr.is_empty(), "{args:?}");
	}
}
