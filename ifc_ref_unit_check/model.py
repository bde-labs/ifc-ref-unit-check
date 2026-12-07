from fractions import Fraction
from typing import Dict, List, NamedTuple, Optional

MAX_FILE_BYTES = 1000000
MAX_DEPTH = 100
CHECKS = ("header", "names", "unit-assignment", "contexts")
DIGITS = "0123456789"


class InputError(Exception):
    """The run exits 2 with one stderr line."""


class Finding(NamedTuple):
    line: int
    check: str
    severity: str
    message: str


class Node:
    def __init__(self, kind: str, text: str, line: int, items: Optional[List["Node"]] = None) -> None:
        self.kind = kind
        self.text = text
        self.line = line
        self.items: List["Node"] = items if items is not None else []


class Part(NamedTuple):
    kind: str
    attrs: List[Node]


class Instance:
    def __init__(self, raw: str, key: Optional[str], line: int, parts: List[Part]) -> None:
        self.raw = raw
        self.key = key
        self.line = line
        self.parts = parts

    @property
    def kind(self) -> str:
        return self.parts[0].kind if self.parts else ""

    @property
    def attrs(self) -> List[Node]:
        return self.parts[0].attrs if self.parts else []


class Model:
    def __init__(self) -> None:
        self.findings: List[Finding] = []
        self.order: List[Instance] = []
        self.instances: Dict[str, Instance] = {}
        self.data_line = 1

    def add(self, line: int, check: str, severity: str, message: str) -> None:
        self.findings.append(Finding(line, check, severity, message))


class Report(NamedTuple):
    findings: List[Finding]
    instances: int
    scales: Dict[str, Optional[Fraction]]


def normalize(raw: str) -> Optional[str]:
    """The name of an instance without leading zeros, or None if raw is not # and digits with a non-zero digit."""
    body = raw[1:]
    if body == "" or any(c not in DIGITS for c in body) or all(c == "0" for c in body):
        return None
    return body.lstrip("0")


def is_number(word: str) -> bool:
    """True for a Part 21 integer or real: optional sign, digits, optional dot and digits, optional exponent."""
    text = word[1:] if word[0] in "+-" else word
    i = 0
    while i < len(text) and text[i] in DIGITS:
        i += 1
    if i == 0:
        return False
    if i == len(text):
        return True
    if text[i] != ".":
        return False
    i += 1
    while i < len(text) and text[i] in DIGITS:
        i += 1
    if i == len(text):
        return True
    if text[i] not in "Ee":
        return False
    i += 1
    if i < len(text) and text[i] in "+-":
        i += 1
    start = i
    while i < len(text) and text[i] in DIGITS:
        i += 1
    return i == len(text) and i > start


def shown(text: str) -> str:
    """Text for an error message: one line, at most 30 characters."""
    one = " ".join(text.split())
    return one if len(one) <= 30 else one[:27] + "..."
