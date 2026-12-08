from typing import Dict, Iterator, List

from .model import Finding, Instance, Model, Node, is_number, normalize


def walk(node: Node) -> Iterator[Node]:
    yield node
    for child in node.items:
        yield from walk(child)


def check_names(model: Model) -> List[Finding]:
    found: List[Finding] = []
    defined: Dict[str, Instance] = {}
    for inst in model.order:
        if inst.key is None:
            found.append(Finding(inst.line, "names", "error", "instance name %s is not # followed by digits with a non-zero digit" % inst.raw))
        elif inst.key in defined:
            first = defined[inst.key]
            found.append(Finding(inst.line, "names", "error", "#%s is defined twice: %s on line %d and %s on line %d" % (inst.key, first.raw, first.line, inst.raw, inst.line)))
        else:
            defined[inst.key] = inst
    model.instances = defined
    edges: Dict[str, List[str]] = {key: [] for key in defined}
    for inst in model.order:
        label = "#" + inst.key if inst.key is not None else inst.raw
        for part in inst.parts:
            for position, attr in enumerate(part.attrs, 1):
                for node in walk(attr):
                    if node.kind == "ref":
                        key = normalize(node.text)
                        if key is None:
                            found.append(Finding(node.line, "names", "error", "%s attribute %d has the reference %s, which is not # followed by digits with a non-zero digit" % (label, position, node.text)))
                        elif key not in defined:
                            found.append(Finding(node.line, "names", "error", "%s attribute %d refers to #%s, which is not defined" % (label, position, key)))
                        elif defined.get(inst.key or "") is inst and key not in edges[inst.key or ""]:
                            edges[inst.key or ""].append(key)
                    elif (node.kind == "num" and not is_number(node.text)) or node.kind == "bad":
                        found.append(Finding(node.line, "names", "error", "token %s is not a Part 21 real number" % node.text))
    found.extend(find_cycles(defined, edges))
    return found


def find_cycles(defined: Dict[str, Instance], edges: Dict[str, List[str]]) -> List[Finding]:
    found: List[Finding] = []
    state: Dict[str, int] = {}
    for start in defined:
        if state.get(start, 0) != 0:
            continue
        state[start] = 1
        stack = [[start, 0]]
        while stack:
            key, index = stack[-1][0], stack[-1][1]
            neighbours = edges[key]
            if index >= len(neighbours):
                state[key] = 2
                stack.pop()
                continue
            stack[-1][1] += 1
            target = neighbours[index]
            seen = state.get(target, 0)
            if seen == 0:
                state[target] = 1
                stack.append([target, 0])
            elif seen == 1:
                path = [item[0] for item in stack]
                loop = path[path.index(target):] + [target]
                found.append(Finding(defined[key].line, "names", "error", "reference cycle: " + " -> ".join("#" + k for k in loop)))
    return found
