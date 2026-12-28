use crate::search::{Batch, Record};
use anyhow::Result;
use serde_json::Value;
use std::io::Write;

#[derive(Clone, Copy)]
pub(crate) enum Format {
	Text,
	Json,
}

pub(crate) fn write(mut writer: impl Write, batch: &Batch, format: Format) -> Result<()> {
	match format {
		Format::Text => write_text(writer, batch),
		Format::Json => {
			serde_json::to_writer(&mut writer, batch)?;
			writeln!(writer)?;
			Ok(())
		}
	}
}

fn write_text(mut writer: impl Write, batch: &Batch) -> Result<()> {
	for (index, record) in batch.results.iter().enumerate() {
		if index > 0 {
			writeln!(writer)?;
		}
		write_record(&mut writer, record)?;
	}
	Ok(())
}

fn write_record(writer: &mut impl Write, record: &Record) -> Result<()> {
	// preserve_order keeps the text labels in the same order as the record schema.
	let Value::Object(fields) = serde_json::to_value(record)? else {
		unreachable!()
	};
	for (name, value) in fields {
		match value {
			Value::Null => writeln!(writer, "{name}:")?,
			Value::String(text) => {
				let mut single_line: String = text.split_whitespace().collect::<Vec<_>>().join(" ");
				// Result text comes from third-party pages; do not emit terminal control sequences.
				single_line.retain(|c| !c.is_control());
				writeln!(writer, "{name}: {single_line}")?;
			}
			other => writeln!(writer, "{name}: {other}")?,
		}
	}
	Ok(())
}
