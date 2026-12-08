from fractions import Fraction
from typing import Dict, List, Optional, Tuple

from .model import Finding, Instance, Model, Node, is_number, normalize

TYPES = ("LENGTHUNIT", "AREAUNIT", "VOLUMEUNIT")
NAMES = {"LENGTHUNIT": "length", "AREAUNIT": "area", "VOLUMEUNIT": "volume"}
UNIT_KINDS = ("IFCSIUNIT", "IFCCONVERSIONBASEDUNIT", "IFCCONVERSIONBASEDUNITWITHOFFSET", "IFCDERIVEDUNIT", "IFCCONTEXTDEPENDENTUNIT")
SI_NAMES = ("METRE", "SQUARE_METRE", "CUBIC_METRE")
SI_POWERS = {"METRE": 1, "SQUARE_METRE": 2, "CUBIC_METRE": 3}
PREFIXES = {"EXA": 18, "PETA": 15, "TERA": 12, "GIGA": 9, "MEGA": 6, "KILO": 3, "HECTO": 2, "DECA": 1, "DECI": -1, "CENTI": -2, "MILLI": -3, "MICRO": -6, "NANO": -9, "PICO": -12, "FEMTO": -15, "ATTO": -18}
TOLERANCE = Fraction(1, 10 ** 6)
L, A, V = TYPES
STANDARD = {
    "inch": (L, Fraction(254, 10000)), "foot": (L, Fraction(3048, 10000)), "us survey foot": (L, Fraction(1200, 3937)),
    "yard": (L, Fraction(9144, 10000)), "mile": (L, Fraction(1609344, 1000)),
    "square inch": (A, Fraction(64516, 10 ** 8)), "square foot": (A, Fraction(9290304, 10 ** 8)),
    "square yard": (A, Fraction(83612736, 10 ** 8)), "square mile": (A, Fraction(2589988110336, 10 ** 6)),
    "cubic inch": (V, Fraction(16387064, 10 ** 12)), "cubic foot": (V, Fraction(28316846592, 10 ** 12)),
    "cubic yard": (V, Fraction(764554857984, 10 ** 12)),
}
TABLE_685 = {
    "yard": Fraction("0.914"), "mile": Fraction("1609"), "square inch": Fraction("0.0006452"), "square foot": Fraction("0.09290"),
    "square mile": Fraction("2588881"), "cubic inch": Fraction("0.00001639"), "cubic foot": Fraction("0.02832"), "cubic yard": Fraction("0.7636"),
}
EXPONENTS = {L: "1,0,0,0,0,0,0", A: "2,0,0,0,0,0,0", V: "3,0,0,0,0,0,0"}


def fmt(value: Fraction) -> str:
    """A decimal string: exact when the value has up to 30 decimals, else rounded to 12."""
    places = 12
    for k in range(31):
        if (value * 10 ** k).denominator == 1:
            places = k
            break
    scaled = round(value * 10 ** places)
    digits = str(abs(scaled)).zfill(places + 1)
    text = digits[:-places] + "." + digits[-places:] if places else digits
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return ("-" if scaled < 0 else "") + text


def target(model: Model, node: Optional[Node]) -> Optional[Instance]:
    if node is None or node.kind != "ref":
        return None
    key = normalize(node.text)
    return model.instances.get(key) if key is not None else None


def number_of(node: Optional[Node]) -> Optional[Fraction]:
    if node is not None and node.kind == "typed" and len(node.items) == 1:
        node = node.items[0]
    if node is None or node.kind != "num" or not is_number(node.text) or len(node.text) > 40:
        return None
    text = node.text
    for mark in "Ee":
        if mark in text and abs(int(text[text.index(mark) + 1:])) > 60:
            return None
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


def unit_type(inst: Instance) -> Optional[str]:
    if inst.kind in UNIT_KINDS and len(inst.attrs) > 1 and inst.attrs[1].kind == "enum":
        return inst.attrs[1].text.upper()
    return None


def unit_scale(model: Model, inst: Instance, seen: Tuple[str, ...] = ()) -> Optional[Fraction]:
    """The factor from this unit to the SI unit, or None when it cannot be resolved."""
    if inst.key is None or inst.key in seen or len(seen) > 8:
        return None
    attrs = inst.attrs
    if inst.kind == "IFCSIUNIT" and len(attrs) == 4:
        if attrs[3].kind != "enum" or attrs[3].text.upper() not in SI_NAMES:
            return None
        if attrs[2].kind == "null":
            return Fraction(1)
        if attrs[2].kind == "enum" and attrs[2].text.upper() in PREFIXES:
            # IfcSIPrefix scales the metre. Area and volume raise that factor to the dimension.
            power = SI_POWERS[attrs[3].text.upper()]
            return Fraction(10) ** (PREFIXES[attrs[2].text.upper()] * power)
        return None
    if inst.kind == "IFCCONVERSIONBASEDUNIT" and len(attrs) == 4:
        measure = target(model, attrs[3])
        if measure is None or measure.kind != "IFCMEASUREWITHUNIT" or len(measure.attrs) != 2:
            return None
        value = number_of(measure.attrs[0])
        base = target(model, measure.attrs[1])
        scale = unit_scale(model, base, seen + (inst.key,)) if base is not None else None
        return value * scale if value is not None and scale is not None else None
    return None


def unit_name(inst: Instance) -> str:
    if inst.kind == "IFCCONVERSIONBASEDUNIT" and len(inst.attrs) == 4 and inst.attrs[2].kind == "str":
        return " ".join(inst.attrs[2].text.lower().replace("_", " ").replace("-", " ").split())
    return ""


def assignment_units(model: Model, assignment: Instance) -> List[Instance]:
    units: List[Instance] = []
    if assignment.attrs and assignment.attrs[0].kind == "list":
        for node in assignment.attrs[0].items:
            inst = target(model, node)
            if inst is not None and unit_type(inst) is not None:
                units.append(inst)
    return units


def scales_of(model: Model, assignment: Optional[Instance]) -> Dict[str, Optional[Fraction]]:
    result: Dict[str, Optional[Fraction]] = {t: None for t in TYPES}
    if assignment is not None:
        for unit in assignment_units(model, assignment):
            kind = unit_type(unit)
            if kind in result and result[kind] is None:
                result[kind] = unit_scale(model, unit)
    return result


def check_conversion_unit(model: Model, unit: Instance, kind: str, found: List[Finding]) -> None:
    label = "#" + (unit.key or "")
    name = unit_name(unit)
    dims = target(model, unit.attrs[0])
    if dims is not None:
        values = [n.text for n in dims.attrs if n.kind == "num"]
        shown = ",".join(values)
        if dims.kind != "IFCDIMENSIONALEXPONENTS" or len(dims.attrs) != 7 or len(values) != 7 or shown.replace("+", "") != EXPONENTS[kind]:
            found.append(Finding(unit.line, "unit-assignment", "error", "the dimensional exponents of the %s unit %s are (%s), expected (%s)" % (kind, label, shown, EXPONENTS[kind])))
    scale = unit_scale(model, unit)
    if name in STANDARD and STANDARD[name][0] == kind and scale is not None:
        expected = STANDARD[name][1]
        if abs(scale - expected) > expected * TOLERANCE:
            note = ", the IFC4 Table 685 value" if TABLE_685.get(name) == scale else ""
            found.append(Finding(unit.line, "unit-assignment", "error", "%s unit %s converts to %s SI, expected %s (tolerance 1 part per million)%s" % (name, label, fmt(scale), fmt(expected), note)))
    measure = target(model, unit.attrs[3])
    base = target(model, measure.attrs[1]) if measure is not None and len(measure.attrs) == 2 else None
    if base is not None and base.kind != "IFCSIUNIT":
        found.append(Finding(unit.line, "unit-assignment", "warning", "the UnitComponent of the %s unit %s is %s, not an IFCSIUNIT (allowed by the IFC documentation, rejected by buildingSMART rule PJS001)" % (kind, label, base.kind)))


def check_assignments(model: Model) -> List[Finding]:
    found: List[Finding] = []
    for assignment in model.instances.values():
        if assignment.kind != "IFCUNITASSIGNMENT":
            continue
        units = assignment_units(model, assignment)
        first: Dict[str, Instance] = {}
        for unit in units:
            kind = unit_type(unit) or ""
            if kind in first:
                found.append(Finding(assignment.line, "unit-assignment", "error", "the unit assignment #%s lists two %s units, #%s and #%s (rule WR01)" % (assignment.key, kind, first[kind].key, unit.key)))
            else:
                first[kind] = unit
            if unit.kind == "IFCCONVERSIONBASEDUNIT" and len(unit.attrs) == 4 and kind in TYPES:
                check_conversion_unit(model, unit, kind, found)
    return found


def unit_class(unit: Optional[Instance]) -> Optional[str]:
    if unit is None:
        return None
    if unit.kind == "IFCSIUNIT":
        return "SI"
    return "imperial" if unit_name(unit) in STANDARD else None


def project_assignment(model: Model, inst: Instance) -> Optional[Instance]:
    if len(inst.attrs) < 9:
        return None
    found = target(model, inst.attrs[8])
    return found if found is not None and found.kind == "IFCUNITASSIGNMENT" else None


def check_contexts(model: Model) -> List[Finding]:
    found: List[Finding] = []
    projects = [i for i in model.instances.values() if i.kind == "IFCPROJECT"]
    if not projects:
        found.append(Finding(model.data_line, "contexts", "error", "the file has no IFCPROJECT, expected exactly 1"))
        return found
    if len(projects) > 1:
        found.append(Finding(projects[1].line, "contexts", "error", "the file has %d IFCPROJECT instances, expected exactly 1" % len(projects)))
    project = projects[0]
    assignment = project_assignment(model, project)
    if len(project.attrs) < 9:
        found.append(Finding(project.line, "contexts", "error", "the IFCPROJECT has %d attributes, expected 9" % len(project.attrs)))
    elif assignment is None:
        node = project.attrs[8]
        if node.kind != "ref":
            found.append(Finding(project.line, "contexts", "error", "the IFCPROJECT UnitsInContext is %s, expected an IFCUNITASSIGNMENT" % ("$" if node.kind == "null" else node.kind)))
        else:
            other = target(model, node)
            if other is not None:
                found.append(Finding(project.line, "contexts", "error", "the IFCPROJECT UnitsInContext %s is a %s, not an IFCUNITASSIGNMENT" % (node.text, other.kind)))
    wanted = scales_of(model, assignment)
    for library in [i for i in model.instances.values() if i.kind == "IFCPROJECTLIBRARY"]:
        other = project_assignment(model, library)
        if assignment is not None and other is not None and other is not assignment and scales_of(model, other) != wanted:
            found.append(Finding(library.line, "contexts", "warning", "the IFCPROJECTLIBRARY #%s has its own unit assignment that differs from the IFCPROJECT's (IfcOpenShell then reads no units)" % library.key))
    if assignment is not None:
        classes: Dict[str, Optional[str]] = {}
        for unit in assignment_units(model, assignment):
            if unit_type(unit) in TYPES and (unit_type(unit) or "") not in classes:
                classes[unit_type(unit) or ""] = unit_class(unit)
        if len(set(v for v in classes.values() if v is not None)) > 1:
            shown = ", ".join("%s is %s" % (NAMES[t], classes[t] or "other") for t in TYPES if t in classes)
            found.append(Finding(assignment.line, "contexts", "warning", "the project units mix imperial and SI: " + shown))
    return found
