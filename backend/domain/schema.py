"""A JSON Schema (draft 2020-12) validator for exactly the keywords ECH0's schemas use, and nothing else.

Copied from ECH0's core (contexts/packaging/domain/schema.py, 0.35.0) for the guide format's schema: Guía reads every
plugin's guide.json now, and no plugin imports another's code.

ECH0 ships no jsonschema dependency. This validator knows a closed set of keywords (`KEYWORDS`); a schema that uses any
other one is refused when it is loaded (`check_schema`), so a newer schema can never be half-applied. The semantics
are the draft's:

- `pattern` is an ECMA-262 search: `$` is the end of the string (Python's `$` also matches before a final newline, so
  it is translated to `\\Z`), and the classes are ASCII (`re.ASCII`).
- `type: integer` is an `int` that is not a `bool`; `enum`, `const` and `uniqueItems` compare JSON values, so `1` and
  `true` differ.
- `$ref` is local only (`#` or `#/...`) and applies next to its siblings.
- `items` applies to the items after `prefixItems`; `additionalProperties` to the keys `properties` does not name.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping

ANNOTATIONS = frozenset({"$schema", "$id", "$comment", "title", "description", "default", "examples", "$defs"})
ONE = frozenset({"not", "if", "then", "else", "additionalProperties", "items", "propertyNames"})
MANY = frozenset({"allOf", "anyOf", "oneOf", "prefixItems"})
MAPS = frozenset({"properties", "$defs"})
VALUES = frozenset({"$ref", "type", "required", "maxLength", "minLength", "maxItems", "minItems", "uniqueItems", "enum",
                    "const", "minimum", "maximum", "pattern"})
KEYWORDS = ANNOTATIONS | ONE | MANY | MAPS | VALUES
# Deeper than this, an instance is refused before it is walked (the manifest's own limit is far lower).
DEPTH_MAX = 64


class SchemaError(ValueError):
    """The schema uses something this validator does not implement: nothing is validated against it."""


def check_schema(schema: object, where: str = "#") -> None:
    """Every keyword in `schema`, at every level, is one this validator implements. Raises SchemaError."""
    if isinstance(schema, bool):
        return
    if not isinstance(schema, dict):
        raise SchemaError(f"{where} is not a schema")
    for key, value in schema.items():
        if key not in KEYWORDS:
            raise SchemaError(f"{where} uses {key!r}, which this validator does not implement")
        if key in ONE:
            check_schema(value, f"{where}/{key}")
        elif key in MANY:
            if not isinstance(value, list):
                raise SchemaError(f"{where}/{key} is not a list")
            for i, sub in enumerate(value):
                check_schema(sub, f"{where}/{key}/{i}")
        elif key in MAPS:
            if not isinstance(value, dict):
                raise SchemaError(f"{where}/{key} is not an object")
            for name, sub in value.items():
                check_schema(sub, f"{where}/{key}/{name}")
        elif key == "$ref" and not (isinstance(value, str) and (value == "#" or value.startswith("#/"))):
            raise SchemaError(f"{where} has a $ref that is not local: {value!r}")


def ecma(pattern: str) -> str:
    """An ECMA-262 pattern as Python reads it: an unescaped `$` outside a class is the end of the string (`\\Z`)."""
    out, i, in_class = [], 0, False
    while i < len(pattern):
        c = pattern[i]
        if c == "\\" and i + 1 < len(pattern):
            out.append(pattern[i:i + 2])
            i += 2
            continue
        if c == "[" and not in_class:
            in_class = True
        elif c == "]" and in_class:
            in_class = False
        elif c == "$" and not in_class:
            c = r"\Z"
        out.append(c)
        i += 1
    return "".join(out)


_compiled: dict[str, re.Pattern[str]] = {}


def _pattern(pattern: str) -> re.Pattern[str]:
    found = _compiled.get(pattern)
    if found is None:
        found = _compiled[pattern] = re.compile(ecma(pattern), re.ASCII)
    return found


def _json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _is(kind: str, value: object) -> bool:
    if kind == "object":
        return isinstance(value, dict)
    if kind == "array":
        return isinstance(value, list)
    if kind == "string":
        return isinstance(value, str)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "null":
        return value is None
    raise SchemaError(f"unknown type {kind!r}")


def depth(value: object) -> int:
    """How deeply `value` nests (a scalar is 0), counted without recursion."""
    deepest, stack = 0, [(value, 0)]
    while stack:
        item, level = stack.pop()
        deepest = max(deepest, level)
        if level > DEPTH_MAX:
            return level
        if isinstance(item, dict):
            stack.extend((v, level + 1) for v in item.values())
        elif isinstance(item, list):
            stack.extend((v, level + 1) for v in item)
    return deepest


class Validator:
    """A loaded schema (`check_schema` passed) that validates instances: `error(instance)` is the first failure, or None."""

    def __init__(self, schema: Mapping) -> None:
        check_schema(schema)
        self.root = schema

    def error(self, instance: object) -> str | None:
        if depth(instance) > DEPTH_MAX:
            return f"it nests deeper than {DEPTH_MAX} levels"
        return self._check(instance, self.root, "")

    def _ref(self, ref: str) -> object:
        node: object = self.root
        if ref == "#":
            return node
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(node, dict) or part not in node:
                raise SchemaError(f"$ref {ref!r} names nothing")
            node = node[part]
        return node

    def _check(self, value: object, schema: object, at: str) -> str | None:
        if schema is True:
            return None
        if schema is False:
            return f"{at or '/'}: not allowed"
        assert isinstance(schema, dict)
        where = at or "/"
        if "$ref" in schema:
            problem = self._check(value, self._ref(schema["$ref"]), at)
            if problem:
                return problem
        if "type" in schema:
            kinds = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
            if not any(_is(k, value) for k in kinds):
                return f"{where}: not of type {'/'.join(kinds)}"
        if "const" in schema and _json(value) != _json(schema["const"]):
            return f"{where}: must be {_json(schema['const'])}"
        if "enum" in schema and _json(value) not in {_json(v) for v in schema["enum"]}:
            return f"{where}: not one of the allowed values"
        if isinstance(value, str):
            if "maxLength" in schema and len(value) > schema["maxLength"]:
                return f"{where}: longer than {schema['maxLength']} characters"
            if "minLength" in schema and len(value) < schema["minLength"]:
                return f"{where}: shorter than {schema['minLength']} characters"
            if "pattern" in schema and not _pattern(schema["pattern"]).search(value):
                return f"{where}: does not match its pattern"
        if _is("number", value):
            if "minimum" in schema and value < schema["minimum"]:  # type: ignore[operator]
                return f"{where}: below {schema['minimum']}"
            if "maximum" in schema and value > schema["maximum"]:  # type: ignore[operator]
                return f"{where}: above {schema['maximum']}"
        if isinstance(value, list):
            problem = self._array(value, schema, at)
            if problem:
                return problem
        if isinstance(value, dict):
            problem = self._object(value, schema, at)
            if problem:
                return problem
        for sub in schema.get("allOf", []):
            problem = self._check(value, sub, at)
            if problem:
                return problem
        if "anyOf" in schema and not any(self._check(value, sub, at) is None for sub in schema["anyOf"]):
            return f"{where}: matches none of its alternatives"
        if "oneOf" in schema and sum(self._check(value, sub, at) is None for sub in schema["oneOf"]) != 1:
            return f"{where}: does not match exactly one of its alternatives"
        if "not" in schema and self._check(value, schema["not"], at) is None:
            return f"{where}: matches what it must not"
        if "if" in schema:
            branch = "then" if self._check(value, schema["if"], at) is None else "else"
            if branch in schema:
                problem = self._check(value, schema[branch], at)
                if problem:
                    return problem
        return None

    def _array(self, value: list, schema: dict, at: str) -> str | None:
        where = at or "/"
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            return f"{where}: more than {schema['maxItems']} items"
        if "minItems" in schema and len(value) < schema["minItems"]:
            return f"{where}: fewer than {schema['minItems']} items"
        if schema.get("uniqueItems") and len({_json(v) for v in value}) != len(value):
            return f"{where}: items are not unique"
        prefix = schema.get("prefixItems", [])
        for i, item in enumerate(value):
            sub = prefix[i] if i < len(prefix) else schema.get("items", True)
            problem = self._check(item, sub, f"{at}/{i}")
            if problem:
                return problem
        return None

    def _object(self, value: dict, schema: dict, at: str) -> str | None:
        where = at or "/"
        for name in schema.get("required", []):
            if name not in value:
                return f"{where}: {name!r} is required"
        properties = schema.get("properties", {})
        for name, item in value.items():
            if "propertyNames" in schema:
                problem = self._check(name, schema["propertyNames"], f"{at}/{name}")
                if problem:
                    return problem
            if name in properties:
                sub = properties[name]
            elif "additionalProperties" in schema:
                sub = schema["additionalProperties"]
            else:
                continue
            problem = self._check(item, sub, f"{at}/{name}")
            if problem:
                return problem
        return None
