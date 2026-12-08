# ifc-ref-unit-check

Catch broken references and wrong imperial unit factors in an IFC file before a viewer or quantity takeoff does.

[![Checks](https://github.com/bde-labs/ifc-ref-unit-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/ifc-ref-unit-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

An offline pre-flight for made-up IFC building-model files (the open format architects and builders use to swap 3D models; plain text where every line looks like `#n=IFCWALL(...)` with `n` a number). It reads the file the way ISO 10303-21 ("Part 21") lays it out and reports, with line numbers, what would trip up a viewer or quantity takeoff: references to missing instances, a name defined twice, loops, garbage numbers, a wrong header order and wrong imperial unit factors. It only reads the files you name: no network, nothing is written or fixed.

**This checks file structure and units only. It is not IFC schema validation and not a substitute for the buildingSMART Validation Service.** All samples are invented.

## Quickstart

Run it without installing:

```
uvx --from git+https://github.com/bde-labs/ifc-ref-unit-check ifc-ref-unit-check model.ifc
```

Or install it:

```
pipx install git+https://github.com/bde-labs/ifc-ref-unit-check
ifc-ref-unit-check model.ifc
```

Or run it from a checkout. The six invented sample files are written by `samples/make_samples.py` (into `samples/` by default, or into the folder you name), so the repository holds no `.ifc` files:

```
$ python3 -B samples/make_samples.py >/dev/null   # prints the six paths it writes
$ python3 -B -m ifc_ref_unit_check samples/valid-feet.ifc
samples/valid-feet.ifc: 14 instances, 0 errors, 0 warnings; length 0.3048, area 0.09290304, volume 0.028316846592
$ python3 -B -m ifc_ref_unit_check samples/dangling-ref.ifc
samples/dangling-ref.ifc:22 names error: #A attribute 4 refers to #B, which is not defined
samples/dangling-ref.ifc: 15 instances, 1 errors, 0 warnings; length 0.3048, area 0.09290304, volume 0.028316846592
$ echo $?
1
```

In the real output `#A` is instance 15 and `#B` is instance 99, written as `#` plus the number.

Add `--json` for one JSON object for each file, with `file`, `summary`, `instances`, `scales` and `findings`.

## Run

```
python3 -B -m ifc_ref_unit_check [--json] FILE...
bash check
```

Output: one line per finding, `<file>:<line> <check-id> <severity>: <message>`, then a summary line with the instance count and the length, area and volume scales in SI. Exit 1 on any `error`, 0 otherwise, 2 for an unreadable, empty or oversized file, an unterminated string, list or comment, a syntax error, or an ANCHOR or REFERENCE section.

## Checks

- `header`: starts `ISO-10303-21;`; one HEADER with FILE_DESCRIPTION (2 attributes), FILE_NAME (7), FILE_SCHEMA (1, a non-empty list) in that order; that HEADER before the one DATA section; every section closed by `ENDSEC;`; ends `END-ISO-10303-21;`.
- `names`: names are `#` plus digits with a non-zero digit; leading zeros are ignored, so `#` followed by `014` and `#` followed by `14` are one name; undefined references (forward references are fine), reference cycles and tokens that are not Part 21 reals (`-1.#IND`, `NaN`) are errors.
- `unit-assignment`: two units of one type (rule WR01); wrong dimensional exponents; an SI prefix is raised to the length, area, or volume power (a milli square metre is 1e-6 square metres, not 1e-3); for the standard conversion-based units (inch, foot, US survey foot, yard, mile and their square and cubic forms) the factor to SI is compared with the exact value (1 in = 0.0254 m) at 1e-6, like buildingSMART rule PJS001. The IFC4 Table 685 values are named. A UnitComponent that is not an IFCSIUNIT is a warning.
- `contexts`: exactly one IFCPROJECT with an IFCUNITASSIGNMENT; warnings for a project library with different units and for imperial length with SI area or volume.

Unit factors come from the exact definitions, not from a table; the acre is left out because the IFC 4.3 acre is the US survey acre. No standard text and no IfcOpenShell or validator code is used.

Not covered: entity attributes and types, geometry, other unit types, IFC-XML, ifcJSON, ifcZIP, fixing files.

## Contributing

Report bugs and request checks at https://github.com/bde-labs/ifc-ref-unit-check/issues. Ask questions and share sample files (invented ones only) at https://github.com/bde-labs/ifc-ref-unit-check/discussions. Run `bash check` before you open a pull request.
