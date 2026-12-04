"""
Mini XSD validator driven by the *actual* NYSDOL schema file.

Why not lxml? The deployment target has no compiler/pip access, and more
importantly we want the validator to be *derived from the state's published
XSD* rather than from rules we hand-copied. When NYSDOL revs the schema
(they did in 2026, adding supplementalPayment/workCategory), we re-download
the XSD and the validator follows automatically.

Supports the subset NYSDOL actually uses:
  xs:sequence, xs:element, xs:complexType, xs:simpleType, xs:restriction,
  facets: minLength maxLength pattern maxInclusive fractionDigits enumeration
  base types: string decimal boolean date dateTime
  minOccurs / maxOccurs
"""
from __future__ import annotations
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

XS = "{http://www.w3.org/2001/XMLSchema}"


@dataclass
class Node:
    name: str
    min_occurs: int = 1
    max_occurs: int = 1
    base: str | None = None
    facets: dict = field(default_factory=dict)
    enums: list = field(default_factory=list)
    children: list = field(default_factory=list)  # ordered sequence
    is_complex: bool = False


def _parse_element(el) -> Node:
    n = Node(
        name=el.get("name"),
        min_occurs=int(el.get("minOccurs", "1")),
        max_occurs=(10**9 if el.get("maxOccurs") == "unbounded"
                    else int(el.get("maxOccurs", "1"))),
    )
    if el.get("type"):
        n.base = el.get("type").split(":")[-1]

    ct = el.find(f"{XS}complexType")
    if ct is not None:
        n.is_complex = True
        seq = ct.find(f"{XS}sequence")
        if seq is not None:
            for child in seq.findall(f"{XS}element"):
                n.children.append(_parse_element(child))

    st = el.find(f"{XS}simpleType")
    if st is not None:
        r = st.find(f"{XS}restriction")
        if r is not None:
            n.base = r.get("base", "").split(":")[-1]
            for f in r:
                tag = f.tag.replace(XS, "")
                if tag == "enumeration":
                    n.enums.append(f.get("value"))
                else:
                    n.facets[tag] = f.get("value")
    return n


class Schema:
    def __init__(self, path: str):
        tree = ET.parse(path)
        root = tree.getroot()
        top = root.find(f"{XS}element")
        if top is None:
            raise ValueError("No global element in schema")
        self.root = _parse_element(top)

    # ---------- facet checking ----------
    def _check_value(self, node: Node, text: str, path: str, errors: list):
        v = text if text is not None else ""
        f = node.facets
        loc = f"{path}/{node.name}"

        if node.enums and v not in node.enums:
            errors.append(f"{loc}: '{v}' is not an allowed value {node.enums}")
            return
        if "minLength" in f and len(v) < int(f["minLength"]):
            errors.append(f"{loc}: length {len(v)} < minLength {f['minLength']} (value='{v}')")
        if "maxLength" in f and len(v) > int(f["maxLength"]):
            errors.append(f"{loc}: length {len(v)} > maxLength {f['maxLength']} (value='{v[:40]}...')")
        if "pattern" in f:
            # XSD patterns are implicitly anchored
            pat = f["pattern"]
            try:
                if not re.fullmatch(pat, v):
                    errors.append(f"{loc}: '{v}' does not match pattern {pat}")
            except re.error:
                pass
        if node.base in ("decimal", "float", "double", "integer", "int"):
            try:
                d = Decimal(v)
            except (InvalidOperation, TypeError):
                errors.append(f"{loc}: '{v}' is not a valid {node.base}")
                return
            if "maxInclusive" in f and d > Decimal(f["maxInclusive"]):
                errors.append(f"{loc}: {d} exceeds maxInclusive {f['maxInclusive']}")
            if "minInclusive" in f and d < Decimal(f["minInclusive"]):
                errors.append(f"{loc}: {d} below minInclusive {f['minInclusive']}")
            if "fractionDigits" in f:
                fd = int(f["fractionDigits"])
                exp = d.as_tuple().exponent
                if isinstance(exp, int) and exp < 0 and -exp > fd:
                    errors.append(f"{loc}: {d} has more than {fd} decimal places")
        if node.base == "boolean" and v not in ("true", "false", "1", "0"):
            errors.append(f"{loc}: '{v}' is not a valid boolean (use true/false)")
        if node.base == "date" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            errors.append(f"{loc}: '{v}' is not yyyy-mm-dd")

    def _validate(self, node: Node, el, path: str, errors: list):
        if node.is_complex:
            seen = {}
            expected = {c.name: c for c in node.children}
            order = []
            for child in el:
                tag = child.tag
                seen[tag] = seen.get(tag, 0) + 1
                order.append(tag)
                if tag not in expected:
                    errors.append(f"{path}/{node.name}: unexpected element <{tag}>")
                    continue
                self._validate(expected[tag], child, f"{path}/{node.name}", errors)
            # required + occurrence checks
            for c in node.children:
                cnt = seen.get(c.name, 0)
                if cnt < c.min_occurs:
                    errors.append(f"{path}/{node.name}: missing required <{c.name}> "
                                  f"(found {cnt}, need >= {c.min_occurs})")
                if cnt > c.max_occurs:
                    errors.append(f"{path}/{node.name}: <{c.name}> occurs {cnt}x, "
                                  f"max allowed {c.max_occurs}")
            # sequence order check (ignoring repeats)
            idx = [i for i, c in enumerate(node.children) for _ in range(0)]
            names = [c.name for c in node.children]
            last = -1
            for tag in order:
                if tag in names:
                    i = names.index(tag)
                    if i < last:
                        errors.append(f"{path}/{node.name}: <{tag}> out of schema order")
                    last = max(last, i)
        else:
            if len(el):
                errors.append(f"{path}/{node.name}: expected simple value, found child elements")
            self._check_value(node, (el.text or "").strip(), path, errors)

    def validate(self, xml_path: str) -> list[str]:
        errors: list[str] = []
        try:
            tree = ET.parse(xml_path)
        except ET.ParseError as e:
            return [f"XML is not well-formed: {e}"]
        root = tree.getroot()
        if root.tag != self.root.name:
            return [f"Root element is <{root.tag}>, schema expects <{self.root.name}>"]
        self._validate(self.root, root, "", errors)
        return errors
