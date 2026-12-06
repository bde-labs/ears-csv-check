import contextlib
import io
import json
import os
import tempfile
from typing import Any, Dict, List
import unittest

from ears_csv_check import rules
from ears_csv_check.checks import check_file
from ears_csv_check.cli import main, read_text
from ears_csv_check.layout import load_layout
from ears_csv_check.model import InputError
from ears_csv_check.split import split_line

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYOUT_PATH = os.path.join(ROOT, "layout.csv")
SPECS = load_layout(read_text(LAYOUT_PATH), "layout.csv")
CLEAN = [0, "findings: 0 errors, 0 warnings" + chr(10), ""]
NAME = "101EARS113026.csv"
Q = chr(34)
AJR_FIELDS = ["AJR001", "AJR002", "AJR003", "AJR004", "AJR005", "AJR006", "AJR007", "AJR030", "AJR031", "AJR034", "AJR035", "AJR046"]


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


def run(argv: List[str]) -> List[Any]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return [code, out.getvalue(), err.getvalue()]


def ajr(**changes: str) -> str:
    values: Dict[str, str] = dict(zip(AJR_FIELDS, ["AJR", "2026", "101", "000100", "00", "A", "R-1", "OWNER-1", "A1", "0", "1000", ""]))
    values.update(changes)
    return ",".join(values[f] for f in AJR_FIELDS)


def school(**changes: str) -> str:
    return ajr(**dict({"AJR004": "001902", "AJR005": "02", "AJR006": ""}, **changes))


def tu2(unit: str = "001902", value: str = "500", district: str = "101") -> str:
    return "TU2,%s,%s,02,%s" % (district, unit, value)


def aud(account: str = "R-1", unit: str = "000100") -> str:
    return "AUD,101,%s,A,%s,1.000" % (unit, account)


def file_text(*lines: str) -> str:
    return chr(10).join(lines) + chr(10)


def base(*extra: str) -> List[str]:
    return [ajr(), school()] + list(extra)


def got(lines: List[str], name: str = NAME) -> List[str]:
    return ["%d %s %s" % (f.line, f.check, f.severity) for f in check_file(file_text(*lines), name, SPECS)]


def messages(lines: List[str], name: str = NAME) -> List[str]:
    return [f.message for f in check_file(file_text(*lines), name, SPECS)]


class EarsTests(unittest.TestCase):
    def test_clean_three_record_sample_exits_0(self) -> None:
        self.assertEqual(run(["--layout", LAYOUT_PATH, sample("101EARS113026.csv")]), CLEAN)
        self.assertEqual(got(base(tu2())), [])

    def test_file_name_rules(self) -> None:
        self.assertEqual(got(base(), "101EARS113026.csv"), [])
        for bad in ("EARS113026.csv", "101ears113026.csv", "101EARS113026.CSV", "101EARS11302.csv", "1O1EARS113026.csv", "101EARS113026.csv.zip"):
            self.assertEqual(got(base(), bad), ["0 file-name error"], bad)
        self.assertEqual(messages(base(), "EARS113026.csv")[0], "the file name EARS113026.csv must be XXXEARSMMDDYY.csv: three digits, EARS, six digits and .csv (manual: EARS File Submission Process)")

    def test_district_191_fails_and_101_passes(self) -> None:
        lines = [ajr(AJR003="191"), school(AJR003="191")]
        self.assertEqual(got(lines, "191EARS113026.csv"), ["0 file-name error"])
        self.assertEqual(messages(lines, "191EARS113026.csv"), ["the district number 191 must be 001 to 254 except 191 (manual: EARS File Submission Process)"])
        for number in ("000", "255"):
            self.assertEqual(got([ajr(AJR003=number), school(AJR003=number)], number + "EARS113026.csv"), ["0 file-name error"])
        for number in ("001", "254"):
            self.assertEqual(got([ajr(AJR003=number), school(AJR003=number)], number + "EARS113026.csv"), [])

    def test_name_date_must_be_real(self) -> None:
        self.assertEqual(got(base(), "101EARS023026.csv"), ["0 file-name warning"])
        self.assertEqual(got(base(), "101EARS022924.csv"), [])
        self.assertEqual(got(base(), "101EARS022926.csv"), ["0 file-name warning"])
        self.assertEqual(got(base(), "101EARS133026.csv"), ["0 file-name warning"])

    def test_district_in_name_must_match_every_record(self) -> None:
        lines = [ajr(AJR003="102"), school(), tu2(district="103")]
        self.assertEqual(got(lines), ["1 file-name error", "3 file-name error"])
        self.assertEqual(messages(lines)[0], "AJR003 is 102 but the file name says 101 (manual: EARS File Submission Process)")
        self.assertEqual(got(lines, "bad.csv"), ["0 file-name error"])

    def test_comma_in_number_exits_1_with_the_manual_message(self) -> None:
        wrapped = base(ajr(AJR035=Q + "12,345.67" + Q))
        self.assertEqual(got(wrapped), ["3 numeric-fields error"])
        self.assertIn("causing rejection of the file for bad data", messages(wrapped)[0])
        split = base(ajr(AJR035="12,345.67"))
        self.assertEqual(got(split), ["3 numeric-fields error", "3 record-structure error"])
        self.assertEqual(messages(base(ajr(AJR035="12,345")))[0], "the line has 1 more fields than the layout; a comma in a text field must be wrapped in one pair of double quote characters and a number may not have one (manual: Field Formats)")
        self.assertEqual(messages(split)[0], "AJR035 (field 11) looks like a number split at a comma; a comma in a number causes the system to think the field ended, causing rejection of the file for bad data (manual: Field Formats, Numeric Fields)")
        self.assertEqual(messages(split)[1], "AJR line has 13 fields; the layout excerpt has 12")

    def test_dollar_sign_exits_1(self) -> None:
        self.assertEqual(got(base(ajr(AJR035="$500"))), ["3 numeric-fields error"])
        self.assertEqual(messages(base(ajr(AJR035="$500")))[0], "AJR035 (field 11) contains the character [$]; numeric fields hold digits, a decimal point and a minus sign only (manual: Field Formats, Numeric Fields)")
        for bad in ("5 0", "50%", "1.2.3", "-", "5-", "x"):
            self.assertEqual(got(base(ajr(AJR035=bad))), ["3 numeric-fields error"], bad)
        self.assertEqual(got(base(ajr(AJR035="-12"))), [])

    def test_embedded_double_quote_exits_1(self) -> None:
        self.assertEqual(got(base(ajr(AJR030="Maple " + Q + "4" + Q + " Rd"))), ["3 text-fields error"])
        self.assertEqual(got(base(ajr(AJR030=Q + "Maple " + Q + "4" + Q + ", Rd" + Q))), ["3 text-fields error", "3 record-structure error"])
        self.assertEqual(messages(base(ajr(AJR030="a" + Q + "b")))[0], "AJR030 (field 8) contains a double quote character; text fields may not include double quote marks (manual: Field Formats, Text Fields)")

    def test_unquoted_comma_in_text_exits_1(self) -> None:
        lines = base(ajr(AJR030="Maple, Unit 4"))
        self.assertEqual(got(lines), ["3 text-fields error", "3 record-structure error"])
        self.assertEqual(messages(lines)[0], "the line has 1 more fields than the layout; a comma in a text field must be wrapped in one pair of double quote characters and a number may not have one (manual: Field Formats)")
        short = [ajr()[: ajr().rindex(",")]]
        self.assertEqual(got(short + [school()]), ["1 record-structure error", "2 record-structure warning"])

    def test_quoted_comma_passes(self) -> None:
        self.assertEqual(got(base(ajr(AJR030=Q + "Maple, Unit 4" + Q))), [])
        self.assertEqual(split_line("a," + Q + "b,c" + Q + ",d"), (["a", "b,c", "d"], [False, True, False], False))

    def test_empty_quoted_field_warns(self) -> None:
        self.assertEqual(got(base(ajr(AJR030=Q + Q))), ["3 text-fields warning"])
        self.assertEqual(messages(base(ajr(AJR030=Q + Q)))[0], "AJR030 (field 8) is an empty field wrapped in double quote characters; do not place them around an empty field (manual: Field Formats, Text Fields)")
        self.assertEqual(got(base(ajr(AJR030=""))), [])

    def test_long_text_warns(self) -> None:
        self.assertEqual(got(base(ajr(AJR030="A" * 30))), ["3 text-fields warning"])
        self.assertEqual(messages(base(ajr(AJR030="A" * 30)))[0], "AJR030 (field 8) is 30 characters, longer than the length 25; the manual says to truncate it (manual: Field Formats, Text Fields)")
        self.assertEqual(got(base(ajr(AJR030="A" * 25))), [])
        self.assertEqual(got(base(ajr(AJR030=Q + "A, " + "B" * 22 + Q))), [])

    def test_text_padding_with_spaces_warns(self) -> None:
        self.assertEqual(got(base(ajr(AJR030="OWNER-1 "))), ["3 text-fields warning"])
        self.assertEqual(got(base(ajr(AJR030=" OWNER-1"))), ["3 text-fields warning"])
        self.assertEqual(got(base(ajr(AJR003="101", AJR002="0026"))), [])

    def test_number_digits_and_decimals(self) -> None:
        self.assertEqual(got(base(ajr(AJR035="1234567890123"))), ["3 numeric-fields error"])
        self.assertEqual(got(base(ajr(AJR035="123456789012"))), [])
        self.assertEqual(got(base(ajr(AJR035="1.5"))), ["3 numeric-fields error"])
        self.assertEqual(got(base(ajr(AJR046="12.50"))), [])
        self.assertEqual(got(base(ajr(AJR046="123.5"))), ["3 numeric-fields error"])
        self.assertEqual(got(base(ajr(AJR046="1.234"))), ["3 numeric-fields error"])
        self.assertEqual(messages(base(ajr(AJR046="123.5")))[0], "AJR046 (field 12) has 3 digits left of the decimal point; the length 4 with 2 decimals allows 2 (manual: Field Formats, Numeric Fields)")
        self.assertEqual(got(base(ajr(AJR046=".5"))), [])

    def test_leading_zero_warns_but_decimal_zeros_do_not(self) -> None:
        self.assertEqual(got(base(ajr(AJR034="007"))), ["3 numeric-fields warning"])
        self.assertEqual(got(base(ajr(AJR034="-007"))), ["3 numeric-fields warning"])
        self.assertEqual(got(base(ajr(AJR034="0"))), [])
        self.assertEqual(got(base(ajr(AJR046="0.50"))), [])
        self.assertEqual(got(base(ajr(AJR046="10.00"))), [])

    def test_required_number_must_not_be_empty(self) -> None:
        self.assertEqual(got(base(ajr(AJR034=""))), ["3 numeric-fields error"])
        self.assertEqual(messages(base(ajr(AJR034="")))[0], "AJR034 (field 10) is empty but the layout says it is required")
        self.assertEqual(got(base(ajr(AJR035=""))), [])

    def test_required_text_must_not_be_empty(self) -> None:
        empty_acct = [ajr(AJR007=""), school(AJR007="")]
        self.assertEqual(got(empty_acct), ["1 text-fields error", "2 text-fields error"])
        self.assertEqual(messages(empty_acct)[0], "AJR007 (field 7) is empty but the layout says it is required")
        self.assertEqual(got(base(ajr(AJR031=""))), ["3 text-fields error"])
        self.assertEqual(got(base(tu2(unit=""))), ["3 text-fields error"])
        self.assertEqual(got(base(ajr(AJR031=Q + Q))), ["3 text-fields error", "3 text-fields warning"])
        self.assertEqual(got(base(ajr(AJR031="  "))), ["3 text-fields error", "3 text-fields warning"])
        self.assertEqual(got(base(ajr(AJR006=""))), [])

    def test_account_with_one_ajr_line_warns(self) -> None:
        self.assertEqual(got([ajr()]), ["1 record-structure warning"])
        self.assertEqual(messages([ajr()])[0], "account R-1 has one AJR line; the manual says at least two (county data and school district data) (manual: Account Jurisdiction Record (AJR))")
        self.assertEqual(got([ajr(), school(), ajr(AJR007="R-2")]), ["3 record-structure warning"])

    def test_d1_without_aud_warns(self) -> None:
        d1 = [ajr(AJR031="D1"), school(AJR031="D1")]
        self.assertEqual(got(d1), ["1 record-structure warning", "2 record-structure warning"])
        self.assertEqual(messages(d1)[0], "category D1 account R-1 in taxing unit 000100 has no AUD line (manual: Exhibit 1, Record Types and Description)")
        self.assertEqual(got(d1 + [aud(), aud(unit="001902")]), [])
        self.assertEqual(got(d1 + [aud()]), ["2 record-structure warning"])
        self.assertEqual(got([ajr(AJR031="D1", AJR035="0"), school(AJR031="D1", AJR035="0")]), [])
        self.assertEqual(got([ajr(AJR031="D1", AJR006="B"), school(AJR031="D1")]), ["2 record-structure warning"])
        self.assertEqual(got([ajr(AJR031="D1", AJR006="C"), ajr(AJR031="D1", AJR006="C", AJR004="000200")]), [])

    def test_unit_type_01_fails(self) -> None:
        self.assertEqual(got([ajr(AJR005="01"), school()]), ["1 record-structure error"])
        self.assertEqual(messages([ajr(AJR005="01"), school()])[0], "taxing unit type 01 (appraisal district) is not accepted (manual: EARS File Errors, Including appraisal district records in EARS file)")
        self.assertEqual(got(base("TU2,101,000100,01,500")), ["3 record-structure error"])

    def test_eleventh_tu2_line_fails(self) -> None:
        ten = base(*[tu2() for _ in range(10)])
        self.assertEqual(got(ten), [])
        eleven = ten + [tu2()]
        self.assertEqual(got(eleven), ["13 record-structure error"])
        self.assertEqual(messages(eleven)[0], "taxing unit 001902 has more than 10 TU2 lines (manual: Exhibit 1, Record Types and Description)")
        self.assertEqual(got(ten + [tu2(unit="000100")]), [])
        self.assertEqual(got(base(tu2(value="0"))), ["3 record-structure warning"])
        self.assertEqual(got(base(tu2(value="x"))), ["3 numeric-fields error"])

    def test_unknown_record_type_and_field_count(self) -> None:
        self.assertEqual(got(base("XXX,1,2")), ["3 record-structure error"])
        self.assertEqual(messages(base("XXX,1,2"))[0], "the first field [XXX] is not a record type (AJR, AUD or TU2) (manual: Exhibit 1, Record Types and Description)")
        self.assertEqual(messages(base("AUD,101,000100"))[0], "AUD line has 3 fields; the layout excerpt has 6")
        self.assertEqual(got(base("")), ["3 record-structure error"])
        self.assertEqual(messages(base(""))[0], "the first field [] is not a record type (AJR, AUD or TU2) (manual: Exhibit 1, Record Types and Description)")

    def test_splitter_follows_the_manual_not_rfc_4180(self) -> None:
        self.assertEqual(split_line(""), ([""], [False], False))
        self.assertEqual(split_line("a,,b,"), (["a", "", "b", ""], [False, False, False, False], False))
        self.assertEqual(split_line(Q + Q + "," + Q + Q), (["", ""], [True, True], False))
        self.assertEqual(split_line(Q + "a" + Q + Q + "b" + Q), (["a" + Q + Q + "b"], [True], False))
        self.assertEqual(split_line("x" + Q + "y," + Q + "z" + Q), (["x" + Q + "y", "z"], [False, True], False))

    def test_unclosed_quote_and_blank_lines_and_empty_file(self) -> None:
        self.assertEqual(split_line("a," + Q + "b,c"), (["a", "b,c"], [False, True], True))
        lines = base(ajr(AJR030=Q + "OWNER-1"))
        self.assertEqual(got(lines), ["3 record-structure error", "3 record-structure error"])
        self.assertEqual(messages(lines)[0], "a field that starts with a double quote is never closed (manual: Field Formats, Text Fields)")
        self.assertEqual([f.message for f in check_file("", NAME, SPECS)], ["the file has no records"])
        crlf = (ajr() + chr(13) + chr(10) + school() + chr(13) + chr(10))
        self.assertEqual([f.severity for f in check_file(crlf, NAME, SPECS)], [])

    def test_json_output_format(self) -> None:
        result = run(["--layout", LAYOUT_PATH, "--json", sample("101EARS113026.csv"), sample("191EARS023026.csv")])
        self.assertEqual(result[0], 1)
        self.assertEqual(result[2], "")
        doc = json.loads(result[1])
        self.assertEqual(sorted(doc), ["files", "summary"])
        self.assertEqual(doc["summary"], {"errors": 12, "warnings": 7})
        self.assertEqual([f["file"] for f in doc["files"]], ["101EARS113026.csv", "191EARS023026.csv"])
        self.assertEqual(doc["files"][0]["findings"], [])
        self.assertEqual(sorted(doc["files"][1]["findings"][0]), ["check", "line", "message", "severity"])
        self.assertEqual(result[1], json.dumps(doc, indent=2, sort_keys=True) + chr(10))

    def test_committed_samples(self) -> None:
        bad = run(["--layout", LAYOUT_PATH, sample("191EARS023026.csv")])
        lines = bad[1].splitlines()
        self.assertEqual(bad[0], 1)
        self.assertEqual(lines[-1], "findings: 12 errors, 7 warnings (file-name 3, text-fields 4, numeric-fields 4, record-structure 8)")
        self.assertEqual(lines[0], "191EARS023026.csv:0 file-name error: the district number 191 must be 001 to 254 except 191 (manual: EARS File Submission Process)")
        self.assertEqual(len(lines), 20)
        self.assertEqual(run(["--layout", LAYOUT_PATH, sample("101EARS113026.csv"), sample("101EARS113026.csv")]), CLEAN)

    def test_bad_layout_exits_2(self) -> None:
        got_bad = run(["--layout", sample("layout-bad.csv"), sample("101EARS113026.csv")])
        self.assertEqual(got_bad, [2, "", "error: layout-bad.csv: the header must be record,position,field_id,type,length,decimals,required" + chr(10)])
        header = ",".join(rules.LAYOUT_COLUMNS) + chr(10)
        with open(LAYOUT_PATH, encoding="utf-8") as fh:
            good = fh.read()
        cases = [
            header + "XXX,1,F1,text,3,,y" + chr(10),
            header + "AJR,2,AJR001,text,3,,y" + chr(10),
            header + "AJR,1,AJR001,date,3,,y" + chr(10),
            header + "AJR,1,AJR001,text,0,,y" + chr(10),
            header + "AJR,1,AJR001,text,3,,maybe" + chr(10),
            good.replace("AJR,0,field_count,count,12,,", "AJR,0,field_count,count,11,,"),
            good.replace("AJR,7,AJR007,text,30,,y", "AJR,7,AJR008,text,30,,y"),
            good.replace("AJR,11,AJR035,number,12,0,n", "AJR,11,AJR035,text,12,,n"),
            good + "TU2,0,field_count,count,5,,",
            good.replace("AUD,6,AUD009,number,14,3,n", "AUD,6,AUD009,number,14,15,n"),
            good.replace("AJR,8,AJR030,text,25,,n", "AJR,8,AJR007,text,25,,n"),
            good.replace("AUD,6,AUD009,number,14,3,n", "AUD,6,AUD007,number,14,3,n"),
            good.replace("AJR,8,AJR030,text,25,,n", "AJR,8,,text,25,,n"),
        ]
        for text in cases:
            with self.assertRaises(InputError):
                load_layout(text, "l.csv")
        dup_layout = good.replace("AJR,8,AJR030,text,25,,n", "AJR,8,AJR007,text,25,,n")
        with self.assertRaises(InputError) as ctx:
            load_layout(dup_layout, "dup.csv")
        self.assertIn("duplicate field_id AJR007 in AJR", str(ctx.exception))
        with tempfile.TemporaryDirectory() as tmp:
            dup_path = os.path.join(tmp, "dup-layout.csv")
            with open(dup_path, "w", encoding="utf-8") as fh:
                fh.write(dup_layout)
            cli_dup = run(["--layout", dup_path, sample("101EARS113026.csv")])
            self.assertEqual(cli_dup[0], 2)
            self.assertEqual(cli_dup[1], "")
            self.assertIn("duplicate field_id AJR007 in AJR", cli_dup[2])
        self.assertEqual(sorted(load_layout(good, "l.csv")), ["AJR", "AUD", "TU2"])
        self.assertEqual(SPECS["AJR"].count, 12)

    def test_unreadable_files_and_usage_exit_2(self) -> None:
        self.assertEqual(run(["--layout", LAYOUT_PATH, sample("missing.csv")]), [2, "", "error: missing.csv: cannot read the file" + chr(10)])
        self.assertEqual(run(["--layout", sample("missing.csv"), sample("101EARS113026.csv")]), [2, "", "error: missing.csv: cannot read the file" + chr(10)])
        usage = [2, "", "error: expected --layout layout.csv [--json] FILE..." + chr(10)]
        for argv in ([], ["--bogus"], ["a.csv"], ["--layout", LAYOUT_PATH], ["--layout"], ["--layout", "a", "--layout", "b", "c"], ["--layout", LAYOUT_PATH, "--json", "--json", "a.csv"], ["--layout", LAYOUT_PATH, ""]):
            self.assertEqual(run(argv), usage, argv)


if __name__ == "__main__":
    unittest.main()
