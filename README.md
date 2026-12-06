# ears-csv-check

Check Texas EARS-style appraisal roll CSV files for quotes, lengths, and record shape.

[![Checks](https://github.com/bde-labs/ears-csv-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/ears-csv-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies). `--layout` is required:

```sh
# Run without installing on your own files
uvx --from git+https://github.com/bde-labs/ears-csv-check ears-csv-check --layout layout.csv path/to/roll.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/ears-csv-check
ears-csv-check --layout layout.csv path/to/roll.csv

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/ears-csv-check.git && cd ears-csv-check
python3 -B -m ears_csv_check --layout layout.csv samples/101EARS113026.csv
```

The bundled sample exits 0:

```
findings: 0 errors, 0 warnings
```

A small offline checker for the formatting rules of a Texas appraisal roll file in the style of the Comptroller's EARS submission (Electronic Appraisal Roll Submission), a CSV with no header row and one record per line. It reads the files you give it and reports, in plain words, a wrong file name, quote marks or commas in the wrong place, numbers with characters the manual does not allow, values that are too long or too short, and a few record-structure mistakes. It only reads files. It does not change a file and uses no network.

## What a clean result does not mean

- This checks formatting rules only. It does not say whether the Property Tax Assistance Division (PTAD) will accept a file, and a clean result is not a promise that a real file will be accepted. It gives no tax, valuation or legal advice.
- The rules follow the Comptroller's 2026 Electronic Appraisal Roll Submission Record Layout and Instructions Manual, March 2026 edition (publication 96-1051, the PDF whose SHA-256 starts `e93aa72cb71f`). Other editions differ; for example, retired category codes change by edition. The tool does not validate category codes, except that it reads `D1`.
- `layout.csv` is a reduced excerpt written from Appendix 1 of that manual, kept small for testing: 12 `AJR` fields, 6 `AUD` fields and 5 `TU2` fields, with the manual's field IDs, types and lengths. The real layouts have 111, 159 and 10 fields. So a real file line, which has more fields, is reported as a record-structure error against the excerpt. To check real files you would have to extend the layout file with every field; this was not done.
- Samples are invented: made-up account numbers, owner codes, addresses and values. No real appraisal data or owner name is used.
- Not checked: whether a record must carry a slot for every field ID and how trailing fields are counted (the manual calls all AJR fields mandatory in 2026 but lists leave-blank cases per field); the AUD and TU2 field tables were not read in detail; local appraisal districts publish their own download layouts, which this tool does not cover. Out of scope: real EARS files, the MIF (Form 50-792), category-code and exemption logic, the Comptroller's own validation programs, the 2 percent error rate, and SFTP submission.

## Run

From this folder: `python3 -B -m ears_csv_check --layout layout.csv [--json] FILE...`. `bash check` runs the unit tests and the committed samples, offline.

## The layout file

`layout.csv` has the header `record,position,field_id,type,length,decimals,required`. Each row names a field of the record type `AJR`, `AUD` or `TU2`: position from 1, the manual's field ID, `text` or `number`, the length, the number of decimals (numbers) and `y` or `n` for required. A row with the field ID `field_count` and position 0 gives the number of fields in the excerpt. A layout that is damaged or lacks a field the checks need is exit 2.

## Output and exit codes

Text output is one line per finding, `FILE:LINE CHECK-ID SEVERITY: message (manual: SECTION)`, then `findings: E errors, W warnings (CHECK-ID count, ...)`. Line 0 means the finding is about the file name. `--json` prints one JSON document with `files` (each with `file` and `findings`) and `summary` (`errors`, `warnings`), keys sorted. Exit 1 if any finding is an error, 0 otherwise (warnings do not fail). Exit 2, with one line on standard error and nothing on standard output, for a file that is unreadable, over 1,000,000 bytes or not UTF-8, for a bad layout, and for a bad command line.

## Checks

| Check id | Meaning |
|---|---|
| `file-name` | The base name must be three digits, `EARS`, six digits and `.csv` (`XXXEARSMMDDYY.csv`): error. The district must be 001 to 254 except 191: error. The six digits must be a real date (`MMDDYY`): warning. The district must equal `AJR003`, `AUD003` or `TU203` on every record: error per line. A district is compared only when the name has the right shape. |
| `text-fields` | A double quote inside a text field: error. An empty field wrapped in double quotes: warning. More characters than the length (the wrapping quotes are not counted): warning, the manual says to truncate. A leading or trailing space: warning. A line with more fields than the layout is explained, when one reading fits, as an unquoted comma in a text field (error); when two readings fit the message only says the line has too many fields. |
| `numeric-fields` | A character other than digits, one decimal point and a leading minus sign (a comma, `$`, a space, `%`): error. A comma gets the manual's message that it causes the system to think the field ended and the file to be rejected. Too many digits left of the decimal point (length minus decimals) or right of it: error. A leading zero, as in `007`: warning (zeros after the decimal point are not flagged). An empty required number: error. |
| `record-structure` | A first field other than `AJR`, `AUD` or `TU2`: error. A line whose field count differs from the layout excerpt: error showing both counts (lines with a wrong count are not checked field by field). A field that starts with a double quote and is never closed: error. An account (`AJR007`) with fewer than two `AJR` lines: warning. An `AJR` line with category `D1` and a value above zero (`AJR035`) and no `AUD` line for the same account and taxing unit: warning, except county fund types B and C. A taxing unit type `01` on an `AJR` or `TU2` line: error. More than 10 `TU2` lines for one taxing unit: error. A `TU2` taxable value of 0: warning. |

## How lines are split

The manual's rule, not RFC 4180: a field that starts with a double quote ends at the first double quote followed by a comma or the end of the line. The wrapping quotes do not count toward the length. A double quote anywhere else is data, so it is reported.

## Contributing

Bug reports and sanitized fixtures are welcome. Open an [issue](https://github.com/bde-labs/ears-csv-check/issues) or start a [discussion](https://github.com/bde-labs/ears-csv-check/discussions). Run `bash check` from the repository root to verify all tests offline.
