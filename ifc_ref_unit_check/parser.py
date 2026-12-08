from typing import List, NamedTuple, Optional

from .model import MAX_DEPTH, InputError, Instance, Model, Node, Part, normalize, shown

SPACE = " " + chr(9) + chr(10) + chr(13)
PUNCT = "(),;=$*"
STOPS = SPACE + PUNCT + "'"
SECTION_WORDS = ("HEADER", "DATA", "END-ISO-10303-21")
UNSUPPORTED = ("ANCHOR", "REFERENCE")
HEADER_ENTITIES = (("FILE_DESCRIPTION", 2), ("FILE_NAME", 7), ("FILE_SCHEMA", 1))


class Token(NamedTuple):
    kind: str
    text: str
    line: int


def tokenize(text: str) -> List[Token]:
    tokens: List[Token] = []
    i, line, size = 0, 1, len(text)
    while i < size:
        c = text[i]
        if c == chr(10):
            line += 1
            i += 1
        elif c in SPACE:
            i += 1
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                raise InputError("unterminated comment starting at line %d" % line)
            line += text.count(chr(10), i, end)
            i = end + 2
        elif c == "'":
            j = i + 1
            while True:
                k = text.find("'", j)
                if k < 0:
                    raise InputError("unterminated string starting at line %d" % line)
                if text.startswith("''", k):
                    j = k + 2
                    continue
                break
            tokens.append(Token("str", text[i + 1:k].replace("''", "'"), line))
            line += text.count(chr(10), i, k)
            i = k + 1
        elif c in PUNCT:
            tokens.append(Token("punct", c, line))
            i += 1
        else:
            j = i
            while j < size and text[j] not in STOPS and not text.startswith("/*", j):
                j += 1
            word = text[i:j]
            if word[0] == "#":
                kind = "ref"
            elif word[0] == "." and len(word) >= 3 and word[-1] == ".":
                kind = "enum"
            elif word[0] in "0123456789+-.":
                kind = "num"
            else:
                kind = "word"
            tokens.append(Token(kind, word[1:-1] if kind == "enum" else word, line))
            i = j
    return tokens


class Cursor:
    def __init__(self, tokens: List[Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> Optional[Token]:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> Token:
        token = self.peek()
        if token is None:
            raise InputError("unexpected end of file in an unterminated list or record")
        self.pos += 1
        return token

    def expect(self, text: str) -> Token:
        token = self.take()
        if token.kind != "punct" or token.text != text:
            raise InputError("line %d: expected %s but found %s" % (token.line, text, shown(token.text)))
        return token

    def at(self, kind: str, text: str) -> bool:
        token = self.peek()
        return token is not None and token.kind == kind and (token.text.upper() if kind == "word" else token.text) == text


def parse_items(cursor: Cursor, depth: int) -> List[Node]:
    if depth > MAX_DEPTH:
        raise InputError("lists are nested more than %d deep" % MAX_DEPTH)
    items: List[Node] = []
    if cursor.at("punct", ")"):
        cursor.take()
        return items
    while True:
        items.append(parse_value(cursor, depth))
        token = cursor.take()
        if token.kind == "punct" and token.text == ")":
            return items
        if token.kind != "punct" or token.text != ",":
            raise InputError("line %d: expected , or ) but found %s" % (token.line, shown(token.text)))


def parse_value(cursor: Cursor, depth: int) -> Node:
    token = cursor.take()
    if token.kind == "punct":
        if token.text == "$":
            return Node("null", "$", token.line)
        if token.text == "*":
            return Node("star", "*", token.line)
        if token.text == "(":
            return Node("list", "", token.line, parse_items(cursor, depth + 1))
        raise InputError("line %d: unexpected %s" % (token.line, shown(token.text)))
    if token.kind == "word":
        if cursor.at("punct", "("):
            cursor.take()
            return Node("typed", token.text.upper(), token.line, parse_items(cursor, depth + 1))
        return Node("bad", token.text, token.line)
    return Node(token.kind, token.text, token.line)


def parse_header(cursor: Cursor, model: Model, line: int, entities: List[Instance]) -> bool:
    while True:
        token = cursor.peek()
        if token is None or (token.kind == "word" and token.text.upper() in SECTION_WORDS):
            model.add(line, "header", "error", "the HEADER section is not closed by ENDSEC;")
            return False
        if cursor.at("word", "ENDSEC"):
            cursor.take()
            cursor.expect(";")
            return True
        name = cursor.take()
        if name.kind != "word":
            raise InputError("line %d: expected a header entity but found %s" % (name.line, shown(name.text)))
        cursor.expect("(")
        attrs = parse_items(cursor, 1)
        cursor.expect(";")
        entities.append(Instance(name.text, None, name.line, [Part(name.text.upper(), attrs)]))


def parse_data(cursor: Cursor, model: Model, line: int) -> bool:
    while True:
        token = cursor.peek()
        if token is None or (token.kind == "word" and token.text.upper() in SECTION_WORDS):
            model.add(line, "header", "error", "the DATA section is not closed by ENDSEC;")
            return False
        if cursor.at("word", "ENDSEC"):
            cursor.take()
            cursor.expect(";")
            return True
        name = cursor.take()
        if name.kind != "ref":
            raise InputError("line %d: expected an instance name like #%d but found %s" % (name.line, 1, shown(name.text)))
        cursor.expect("=")
        parts: List[Part] = []
        first = cursor.take()
        if first.kind == "word":
            cursor.expect("(")
            parts.append(Part(first.text.upper(), parse_items(cursor, 1)))
        elif first.kind == "punct" and first.text == "(":
            while not cursor.at("punct", ")"):
                word = cursor.take()
                if word.kind != "word":
                    raise InputError("line %d: expected an entity name but found %s" % (word.line, shown(word.text)))
                cursor.expect("(")
                parts.append(Part(word.text.upper(), parse_items(cursor, 1)))
            cursor.take()
            if not parts:
                raise InputError("line %d: an instance has no entity" % first.line)
        else:
            raise InputError("line %d: expected an entity after = but found %s" % (first.line, shown(first.text)))
        cursor.expect(";")
        model.order.append(Instance(name.text, normalize(name.text), name.line, parts))


def check_header(model: Model, entities: List[Instance], line: int) -> None:
    names = [e.kind for e in entities]
    wanted = [name for name, _ in HEADER_ENTITIES]
    for name, count in HEADER_ENTITIES:
        found = [e for e in entities if e.kind == name]
        if not found:
            model.add(line, "header", "error", "the HEADER has no %s" % name)
            continue
        if len(found) > 1:
            model.add(found[1].line, "header", "error", "the HEADER has %d %s entities, expected 1" % (len(found), name))
        attrs = found[0].attrs
        if len(attrs) != count:
            model.add(found[0].line, "header", "error", "%s has %d attributes, expected %d" % (name, len(attrs), count))
        elif name == "FILE_SCHEMA" and (attrs[0].kind != "list" or not attrs[0].items):
            model.add(found[0].line, "header", "error", "FILE_SCHEMA must hold a non-empty list of schema names")
    firsts = [names.index(n) for n in wanted if n in names]
    if len(firsts) == len(wanted) and firsts != sorted(firsts):
        model.add(entities[min(firsts)].line, "header", "error", "the HEADER entities are not in the order FILE_DESCRIPTION, FILE_NAME, FILE_SCHEMA")


def parse(tokens: List[Token]) -> Model:
    model = Model()
    cursor = Cursor(tokens)
    first = tokens[0]
    if cursor.at("word", "ISO-10303-21") and len(tokens) > 1 and tokens[1].text == ";":
        cursor.pos = 2
    else:
        model.add(first.line, "header", "error", "the file does not start with ISO-10303-21;")
    headers: List[Instance] = []
    counts = {"HEADER": 0, "DATA": 0}
    header_line = 1
    ended = False
    while cursor.peek() is not None:
        token = cursor.take()
        word = token.text.upper() if token.kind == "word" else ""
        if word == "HEADER":
            cursor.expect(";")
            counts["HEADER"] += 1
            if counts["HEADER"] == 1:
                header_line = token.line
                parse_header(cursor, model, token.line, headers)
            else:
                parse_header(cursor, model, token.line, [])
        elif word == "DATA":
            if counts["HEADER"] == 0:
                model.add(token.line, "header", "error", "the DATA section appears before HEADER")
            if cursor.at("punct", "("):
                cursor.take()
                parse_items(cursor, 1)
            cursor.expect(";")
            counts["DATA"] += 1
            if counts["DATA"] == 1:
                model.data_line = token.line
            parse_data(cursor, model, token.line)
        elif word == "END-ISO-10303-21":
            cursor.expect(";")
            ended = True
            if cursor.peek() is not None:
                model.add(cursor.take().line, "header", "error", "text after END-ISO-10303-21;")
            break
        elif word in UNSUPPORTED:
            raise InputError("line %d: the %s section is not supported" % (token.line, word))
        else:
            raise InputError("line %d: unexpected %s outside a section" % (token.line, shown(token.text)))
    for name in ("HEADER", "DATA"):
        if counts[name] != 1:
            model.add(header_line if name == "HEADER" else tokens[-1].line, "header", "error", "the file has %d %s sections, expected 1" % (counts[name], name))
    if counts["HEADER"] >= 1:
        check_header(model, headers, header_line)
    if not ended:
        model.add(tokens[-1].line, "header", "error", "the file does not end with END-ISO-10303-21;")
    return model
