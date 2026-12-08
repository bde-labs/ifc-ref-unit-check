import io
import contextlib
import importlib.util
import json
import os
import re
import tempfile
import unittest
from fractions import Fraction
from typing import Dict, List, Optional, Tuple

from ifc_ref_unit_check.cli import main
from ifc_ref_unit_check.model import is_number, normalize
from ifc_ref_unit_check.units import fmt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
NL = chr(10)
# IFC instance names are a hash sign plus digits. This file spells them as "@"
# plus digits; ifc() swaps in the hash sign before the checker reads the text,
# and plain() swaps it back in the checker's output.
HASH = chr(35)


def ifc(text: str) -> str:
    return re.sub(r"@(?=[0-9])", HASH, text)


def plain(text: str) -> str:
    return re.sub(HASH + r"(?=[0-9])", "@", text)


def load_make_samples():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("make_samples", os.path.join(SAMPLES, "make_samples.py"))
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module
HEADER = ["ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('view'),'2;1');",
          "FILE_NAME('t.ifc','2026',('A'),('B'),'p','n','n');",
          "FILE_SCHEMA(('IFC4X3_ADD2'));", "ENDSEC;", "DATA;"]
FOOTER = ["ENDSEC;", "END-ISO-10303-21;"]
PROJECT = "@1=IFCPROJECT('g',$,'House',$,$,$,$,$,@%d);"
FEET = [PROJECT % 14,
        "@2=IFCDIMENSIONALEXPONENTS(1,0,0,0,0,0,0);", "@3=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);",
        "@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.8),@3);", "@5=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'foot',@4);",
        "@6=IFCDIMENSIONALEXPONENTS(2,0,0,0,0,0,0);", "@7=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);",
        "@8=IFCMEASUREWITHUNIT(IFCAREAMEASURE(0.09290304),@7);", "@9=IFCCONVERSIONBASEDUNIT(@6,.AREAUNIT.,'square foot',@8);",
        "@10=IFCDIMENSIONALEXPONENTS(3,0,0,0,0,0,0);", "@11=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);",
        "@12=IFCMEASUREWITHUNIT(IFCVOLUMEMEASURE(0.028316846592),@11);", "@13=IFCCONVERSIONBASEDUNIT(@10,.VOLUMEUNIT.,'cubic foot',@12);",
        "@14=IFCUNITASSIGNMENT((@5,@9,@13));"]
METRIC = [PROJECT % 5, "@2=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);", "@3=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);",
          "@4=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);", "@5=IFCUNITASSIGNMENT((@2,@3,@4));"]
INCH = ["@7=IFCDIMENSIONALEXPONENTS(1,0,0,0,0,0,0);", "@8=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(25.4),@2);",
        "@9=IFCCONVERSIONBASEDUNIT(@7,.LENGTHUNIT.,'inch',@8);", "@10=IFCUNITASSIGNMENT((@9));"]


def build(data: List[str], header: Optional[List[str]] = None, footer: Optional[List[str]] = None) -> str:
    return ifc(NL.join((HEADER if header is None else header) + data + (FOOTER if footer is None else footer)) + NL)


def put(data: List[str], number: int, line: str) -> List[str]:
    return [line if row.startswith("@%d=" % number) else row for row in data]


def run(text: str, *flags: str) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(list(flags) + ["f"], out, err, lambda path: ifc(text))
    return code, plain(out.getvalue()), plain(err.getvalue())


def has(out: str, line: int, check: str, severity: str, fragment: str = "") -> bool:
    prefix = "f:%d %s %s: " % (line, check, severity)
    return any(row.startswith(prefix) and fragment in row for row in out.split(NL))


def counts(out: str) -> Tuple[int, int]:
    last = out.strip().split(NL)[-1]
    parts = last.split("; ")[0].split(", ")
    return int(parts[1].split(" ")[0]), int(parts[2].split(" ")[0])


def swap(code_text: str, old: str, new: str) -> str:
    return code_text.replace(old, new)


def at(number: int) -> int:
    """The file line of instance number n in the FEET and METRIC layouts (the header is 7 lines)."""
    return 7 + number


class UnitTests(unittest.TestCase):
    def test_valid_feet_is_clean_and_shows_the_scales(self) -> None:
        code, out, err = run(build(FEET))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "f: 14 instances, 0 errors, 0 warnings; length 0.3048, area 0.09290304, volume 0.028316846592" + NL)

    def test_valid_metric_is_clean(self) -> None:
        code, out, err = run(build(METRIC))
        self.assertEqual(code, 0)
        self.assertEqual(out, "f: 5 instances, 0 errors, 0 warnings; length 0.001, area 1, volume 1" + NL)

    def test_foot_in_metres_with_an_upper_case_name_is_clean(self) -> None:
        data = put(put(put(FEET, 3, "@3=IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.);"), 4, "@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(0.3048),@3);"), 5, "@5=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'FOOT',@4);")
        self.assertEqual(run(build(data))[0], 0)

    def test_foot_written_as_12_inches_warns_once(self) -> None:
        data = put(FEET, 4, "@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(12.),@16);") + [
            "@15=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(25.4),@3);", "@16=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'inch',@15);"]
        code, out, err = run(build(data))
        self.assertEqual(code, 0)
        self.assertEqual(counts(out), (0, 1))
        self.assertTrue(has(out, at(5), "unit-assignment", "warning", "not an IFCSIUNIT"))
        self.assertIn("length 0.3048,", out)

    def test_cubic_yard_with_the_ifc4_value_names_the_table(self) -> None:
        data = put(put(FEET, 12, "@12=IFCMEASUREWITHUNIT(IFCVOLUMEMEASURE(0.7636),@11);"), 13, "@13=IFCCONVERSIONBASEDUNIT(@10,.VOLUMEUNIT.,'cubic yard',@12);")
        code, out, err = run(build(data))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, at(13), "unit-assignment", "error", "cubic yard unit @13 converts to 0.7636 SI, expected 0.764554857984"))
        self.assertIn("the IFC4 Table 685 value", out)

    def test_prefixed_square_and_cubic_metres_raise_the_prefix(self) -> None:
        data = [
            PROJECT % 5,
            "@2=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);",
            "@3=IFCSIUNIT(*,.AREAUNIT.,.MILLI.,.SQUARE_METRE.);",
            "@4=IFCSIUNIT(*,.VOLUMEUNIT.,.MILLI.,.CUBIC_METRE.);",
            "@5=IFCUNITASSIGNMENT((@2,@3,@4));",
        ]
        code, out, err = run(build(data))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("length 0.001, area 0.000001, volume 0.000000001", out)

    def test_square_foot_in_square_millimetres_is_exact(self) -> None:
        data = put(put(FEET, 7, "@7=IFCSIUNIT(*,.AREAUNIT.,.MILLI.,.SQUARE_METRE.);"), 8, "@8=IFCMEASUREWITHUNIT(IFCAREAMEASURE(92903.04),@7);")
        code, out, err = run(build(data))
        self.assertEqual((code, err, counts(out)), (0, "", (0, 0)))
        self.assertIn("area 0.09290304,", out)

    def test_data_section_before_header_is_an_error(self) -> None:
        text = NL.join(["ISO-10303-21;", "DATA;"] + METRIC + ["ENDSEC;"] + HEADER[1:-1] + ["END-ISO-10303-21;"]) + NL
        code, out, err = run(text)
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(has(out, 2, "header", "error", "the DATA section appears before HEADER"))

    def test_square_inch_62_ppm_off_is_an_error(self) -> None:
        data = put(put(FEET, 8, "@8=IFCMEASUREWITHUNIT(IFCAREAMEASURE(0.0006452),@7);"), 9, "@9=IFCCONVERSIONBASEDUNIT(@6,.AREAUNIT.,'square inch',@8);")
        code, out, err = run(build(data))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, at(9), "unit-assignment", "error", "converts to 0.0006452 SI, expected 0.00064516"))

    def test_us_survey_foot_is_clean(self) -> None:
        data = put(put(FEET, 4, "@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.80060960122),@3);"), 5, "@5=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'US survey foot',@4);")
        code, out, err = run(build(data))
        self.assertEqual((code, counts(out)), (0, (0, 0)))
        self.assertIn("length 0.30480060960122,", out)

    def test_tolerance_is_one_part_per_million(self) -> None:
        near = put(FEET, 4, "@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.8002),@3);")
        far = put(FEET, 4, "@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.8004),@3);")
        self.assertEqual(run(build(near))[0], 0)
        self.assertTrue(has(run(build(far))[1], at(5), "unit-assignment", "error", "foot unit @5 converts to 0.3048004 SI, expected 0.3048"))

    def test_two_length_units_break_wr01(self) -> None:
        data = put(FEET, 14, "@14=IFCUNITASSIGNMENT((@5,@9,@13,@3));")
        code, out, err = run(build(data))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, at(14), "unit-assignment", "error", "two LENGTHUNIT units, @5 and @3 (rule WR01)"))

    def test_dimensional_exponents_must_match_the_unit_type(self) -> None:
        code, out, err = run(build(put(FEET, 6, "@6=IFCDIMENSIONALEXPONENTS(1,0,0,0,0,0,0);")))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, at(9), "unit-assignment", "error", "exponents of the AREAUNIT unit @9 are (1,0,0,0,0,0,0), expected (2,0,0,0,0,0,0)"))
        code, out, err = run(build(put(FEET, 10, "@10=IFCDIMENSIONALEXPONENTS(3,0,0,0,0,0);")))
        self.assertTrue(has(out, at(13), "unit-assignment", "error", "VOLUMEUNIT unit @13 are (3,0,0,0,0,0)"))

    def test_dangling_reference_names_the_line_and_attribute(self) -> None:
        code, out, err = run(build(FEET + ["@15=IFCWALL('0abc',$,'Wall',@99);"]))
        self.assertEqual(code, 1)
        self.assertIn("f:%d names error: @15 attribute 4 refers to @99, which is not defined" % at(15), out)

    def test_leading_zeros_do_not_make_a_new_name(self) -> None:
        code, out, err = run(build(FEET[:14] + ["@014=IFCWALL('a',$,$,$);"]))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, at(15), "names", "error", "@14 is defined twice: @14 on line %d and @014 on line %d" % (at(14), at(15))))
        self.assertEqual((normalize(ifc("@014")), normalize(ifc("@14")), normalize(ifc("@0")), normalize("#"), normalize(ifc("@1a"))), ("14", "14", None, None, None))

    def test_invalid_instance_names(self) -> None:
        code, out, err = run(build(FEET + ["@0=IFCWALL($);", "@12a=IFCWALL($);"]))
        self.assertTrue(has(out, at(15), "names", "error", "instance name @0 is not # followed by digits with a non-zero digit"))
        self.assertTrue(has(out, at(16), "names", "error", "@12a"))

    def test_reference_cycle_is_reported_with_its_path(self) -> None:
        code, out, err = run(build(FEET + ["@15=IFCWALL('a',@16,$,$);", "@16=IFCOWNERHISTORY(@15,$);"]))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, at(16), "names", "error", "reference cycle: @15 -> @16 -> @15"))
        self.assertTrue(has(run(build(FEET + ["@15=IFCWALL('a',@15,$,$);"]))[1], at(15), "names", "error", "cycle: @15 -> @15"))

    def test_bad_real_tokens_are_errors(self) -> None:
        rows = ["@15=IFCPROPERTYSINGLEVALUE('a',$,IFCLENGTHMEASURE(-1.#IND),$);", "@16=IFCPROPERTYSINGLEVALUE('a',$,IFCREAL(1.#INF),$);",
                "@17=IFCPROPERTYSINGLEVALUE('a',$,IFCREAL(NaN),$);"]
        code, out, err = run(build(FEET + rows))
        self.assertEqual(code, 1)
        for number, token in ((15, "-1.#IND"), (16, "1.#INF"), (17, "NaN")):
            self.assertTrue(has(out, at(number), "names", "error", "token %s is not a Part 21 real number" % token))

    def test_good_real_tokens(self) -> None:
        self.assertTrue(all(is_number(word) for word in ("1.", "1.E-3", "-2", "+4.5E+2", "10")))
        self.assertFalse(any(is_number(word) for word in (".5", "1.5E", "1E5", "--1", "1.2.3", "+")))

    def test_header_must_start_with_the_iso_line(self) -> None:
        code, out, err = run(build(FEET, header=HEADER[1:]))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, 1, "header", "error", "does not start with ISO-10303-21;"))

    def test_header_entities_must_be_in_order(self) -> None:
        code, out, err = run(build(FEET, header=HEADER[:2] + [HEADER[3], HEADER[2]] + HEADER[4:]))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, 3, "header", "error", "not in the order FILE_DESCRIPTION, FILE_NAME, FILE_SCHEMA"))

    def test_header_attribute_counts_schema_and_missing_entities(self) -> None:
        short = HEADER[:3] + ["FILE_NAME('t.ifc','2026',('A'),('B'),'p','n');", "FILE_SCHEMA('IFC4');"] + HEADER[5:]
        out = run(build(FEET, header=short))[1]
        self.assertTrue(has(out, 4, "header", "error", "FILE_NAME has 6 attributes, expected 7"))
        self.assertTrue(has(out, 5, "header", "error", "FILE_SCHEMA must hold a non-empty list"))
        self.assertTrue(has(run(build(FEET, header=HEADER[:4] + HEADER[5:]))[1], 2, "header", "error", "the HEADER has no FILE_SCHEMA"))

    def test_unclosed_sections_and_missing_end_marker(self) -> None:
        code, out, err = run(build(FEET, header=HEADER[:5] + HEADER[6:]))
        self.assertTrue(has(out, 2, "header", "error", "the HEADER section is not closed by ENDSEC;"))
        code, out, err = run(build(FEET, footer=[]))
        self.assertTrue(has(out, 7, "header", "error", "the DATA section is not closed by ENDSEC;"))
        self.assertTrue(has(out, at(14), "header", "error", "the file does not end with END-ISO-10303-21;"))
        code, out, err = run(build(FEET, footer=["ENDSEC;"]))
        self.assertEqual(counts(out), (1, 0))

    def test_the_file_needs_exactly_one_project(self) -> None:
        code, out, err = run(build(FEET[1:]))
        self.assertTrue(has(out, 7, "contexts", "error", "the file has no IFCPROJECT"))
        code, out, err = run(build(FEET + ["@15=IFCPROJECT('b',$,'Other',$,$,$,$,$,@14);"]))
        self.assertTrue(has(out, at(15), "contexts", "error", "the file has 2 IFCPROJECT instances, expected exactly 1"))

    def test_project_units_must_be_a_unit_assignment(self) -> None:
        code, out, err = run(build([PROJECT.replace("@%d", "$")] + FEET[1:]))
        self.assertTrue(has(out, at(1), "contexts", "error", "UnitsInContext is $"))
        code, out, err = run(build([PROJECT % 13] + FEET[1:]))
        self.assertTrue(has(out, at(1), "contexts", "error", "UnitsInContext @13 is a IFCCONVERSIONBASEDUNIT"))

    def test_library_with_different_units_warns(self) -> None:
        library = ["@6=IFCPROJECTLIBRARY('g',$,'Lib',$,$,$,$,$,@10);"] + INCH
        code, out, err = run(build(METRIC + library))
        self.assertEqual(code, 0)
        self.assertTrue(has(out, at(6), "contexts", "warning", "IFCPROJECTLIBRARY @6 has its own unit assignment that differs"))

    def test_mixing_imperial_and_si_units_warns(self) -> None:
        code, out, err = run(build(put(FEET, 14, "@14=IFCUNITASSIGNMENT((@5,@7,@13));")))
        self.assertEqual(code, 0)
        self.assertTrue(has(out, at(14), "contexts", "warning", "length is imperial, area is SI, volume is imperial"))

    def test_unterminated_string_list_and_comment_exit_2(self) -> None:
        for row in ("@15=IFCWALL('abc;", "@15=IFCWALL((1,2", "@15=IFCWALL((1,2;", "/* open"):
            code, out, err = run(build(FEET + [row]))
            self.assertEqual((code, out), (2, ""), row)
            self.assertTrue(err.startswith("error: f: "), err)
            self.assertEqual(err.count(NL), 1)

    def test_anchor_and_reference_sections_exit_2(self) -> None:
        for word in ("ANCHOR;", "REFERENCE;"):
            code, out, err = run(build(FEET, footer=["ENDSEC;", word] + FOOTER))
            self.assertEqual((code, out), (2, ""))
            self.assertIn("is not supported", err)

    def test_syntax_errors_and_deep_nesting_exit_2(self) -> None:
        for row in ("@15 IFCWALL($);", "IFCWALL($);", "@15=$;", "@15=IFCWALL($) @16=IFCWALL($);", "@15=IFCWALL(" + "(" * 150 + ")" * 150 + ");"):
            code, out, err = run(build(FEET + [row]))
            self.assertEqual((code, out), (2, ""), row)

    def test_empty_and_unreadable_files_exit_2(self) -> None:
        for text in ("", NL + " " + NL):
            code, out, err = run(text)
            self.assertEqual((code, out, err), (2, "", "error: f: the file is empty" + NL))
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["no-such-file.ifc"], out, err), 2)
        self.assertEqual(err.getvalue(), "error: no-such-file.ifc: cannot read the file" + NL)

    def test_comments_strings_and_line_numbers(self) -> None:
        rows = ["@15=IFCWALL('it''s /* not a comment */',/* a" + NL + "b */$,$,$);", "@16=IFCWALL('x',@99,$,$);"]
        code, out, err = run(build(FEET + rows))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, at(15) + 2, "names", "error", "@16 attribute 2 refers to @99"))

    def test_complex_instances_are_read(self) -> None:
        code, out, err = run(build(FEET + ["@15=(IFCROOT('g',$,$,$)IFCOBJECTDEFINITION()IFCOBJECT(@99));"]))
        self.assertEqual(code, 1)
        self.assertTrue(has(out, at(15), "names", "error", "@15 attribute 1 refers to @99"))
        self.assertEqual(counts(code_text(FEET + ["@15=(IFCROOT('g',$,$,$)IFCOBJECT($));"])), (0, 0))

    def test_usage_errors_exit_2(self) -> None:
        usage = "error: expected [--json] FILE..." + NL
        for argv in ([], ["--json"], ["--bogus", "f"], ["--json", "--json", "f"]):
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(main(argv, out, err, lambda path: build(FEET)), 2, argv)
            self.assertEqual((out.getvalue(), err.getvalue()), ("", usage))

    def test_text_output_has_sorted_findings_and_a_summary(self) -> None:
        code, out, err = run(build(FEET + ["@15=IFCWALL('a',@99,$,$);", "@16=IFCWALL('a',@98,$,$);"], footer=["ENDSEC;"]))
        rows = out.strip().split(NL)
        self.assertEqual(len(rows), 4)
        self.assertEqual([row.split(" ")[0] for row in rows[:3]], ["f:%d" % at(15), "f:%d" % at(16), "f:%d" % (at(16) + 1)])
        self.assertEqual(rows[3], "f: 16 instances, 3 errors, 0 warnings; length 0.3048, area 0.09290304, volume 0.028316846592")

    def test_json_output_keys(self) -> None:
        code, out, err = run(build(FEET + ["@15=IFCWALL('a',@99,$,$);"]), "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(data[0]), ["file", "findings", "instances", "scales", "summary"])
        self.assertEqual(data[0]["scales"], {"length": "0.3048", "area": "0.09290304", "volume": "0.028316846592"})
        self.assertEqual(sorted(data[0]["findings"][0]), ["check", "line", "message", "severity"])

    def test_generated_samples(self) -> None:
        wanted: Dict[str, Tuple[int, str]] = {
            "valid-feet.ifc": (0, "length 0.3048"), "valid-metric.ifc": (0, "length 0.001"),
            "cubic-yard-ifc4.ifc": (1, "IFC4 Table 685"), "dangling-ref.ifc": (1, "refers to @99"),
            "duplicate-name.ifc": (1, "defined twice"), "cycle.ifc": (1, "reference cycle"),
        }
        make_samples = load_make_samples()
        self.assertEqual(sorted(make_samples.TEMPLATES), sorted(wanted))
        with tempfile.TemporaryDirectory() as folder:
            paths = make_samples.write_samples(folder)
            self.assertEqual(sorted(os.listdir(folder)), sorted(wanted))
            self.assertEqual(paths, sorted(paths))
            for name, (code, fragment) in sorted(wanted.items()):
                out, err = io.StringIO(), io.StringIO()
                self.assertEqual(main([os.path.join(folder, name)], out, err), code, name)
                self.assertIn(fragment, plain(out.getvalue()), name)
                with open(os.path.join(folder, name), encoding="utf-8") as handle:
                    self.assertNotIn("@", handle.read(), name)

    def test_make_samples_cli(self) -> None:
        make_samples = load_make_samples()
        with tempfile.TemporaryDirectory() as folder:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(make_samples.main([folder]), 0)
                self.assertEqual(make_samples.main(["a", "b"]), 2)
            self.assertEqual(len(os.listdir(folder)), 6)
            self.assertEqual(len(out.getvalue().splitlines()), 6)
            self.assertEqual(err.getvalue(), "usage: make_samples.py [DIR]" + NL)


def code_text(data: List[str]) -> str:
    return run(build(data))[1]


if __name__ == "__main__":
    unittest.main()
