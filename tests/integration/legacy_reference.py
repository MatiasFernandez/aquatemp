"""The committed reference of what a legacy (aqua_temp_old) config entry does.

test_legacy_behavior.py compares against it, and writes it when run with
--write-legacy-reference. The file is kept short enough to review: products
that behave the same share an entry, and a long list, such as the codes polled,
is written once under "lists" and named wherever it is sent.
"""

from collections.abc import Iterator
from difflib import unified_diff
import json

from utils.common.profile_references import ROOT, group_by_product

LEGACY_BEHAVIOR = ROOT / "tests/integration/legacy_behavior.json"

# Lists longer than this are written once and named
LONGEST_INLINE_LIST = 10
LINE_WIDTH = 220

# Enough of a diff to see what changed when nearly everything did
LONGEST_DIFF = 40


def load_reference() -> dict:
    """The reference as {"products": {id: result}, "scenarios": {name: result}},
    with the named lists back in place."""
    data = json.loads(LEGACY_BEHAVIOR.read_text(encoding="utf-8"))
    lists = data["lists"]
    products = {}

    for part, groups in data["products"].items():
        for group in groups:
            for product_id in group["products"]:
                products.setdefault(product_id, {})[part] = _expand(group[part], lists)

    return {"products": products, "scenarios": _expand(data["scenarios"], lists)}


def write_reference(products: dict[str, dict], scenarios: dict[str, dict]):
    parts = next(iter(products.values()))
    grouped = {
        part: group_by_product(
            part,
            [(product_id, result[part]) for product_id, result in products.items()],
        )
        for part in parts
    }
    lists = {}
    # The products of a group are the point of it, so they stay in place
    data = {
        "products": {
            part: [group | {part: _compact(group[part], lists)} for group in groups]
            for part, groups in grouped.items()
        },
        "scenarios": _compact(scenarios, lists),
    }

    LEGACY_BEHAVIOR.write_text(
        _render({"lists": lists} | data) + "\n", encoding="utf-8"
    )


def differences(part: str, expected: dict, actual, default_product: dict) -> str:
    """A diff from one part of the expected result to what it is now, empty when
    they match.

    Two additions are left out: entities the reference doesn't have, and product
    ids the device lists are asked for besides the reference's. The order of an
    object's keys is ignored too, as it means nothing in JSON. default_product is
    the reference's result for the product the scenarios use.
    """
    # Not every scenario records its entities, as they are the product's
    known_entities = expected.get("entities", default_product["entities"])
    known_products = {
        product_id
        for product_ids in _values_of("product_ids", default_product)
        for product_id in product_ids
    }
    actual = _without_additions({part: actual}, known_entities, known_products)

    diff = list(
        unified_diff(
            _render_with_lists(_sorted_keys({part: expected[part]})).splitlines(),
            _render_with_lists(_sorted_keys(actual)).splitlines(),
            "reference",
            "now",
            n=2,
            lineterm="",
        )
    )

    if len(diff) > LONGEST_DIFF:
        diff[LONGEST_DIFF:] = [f"... and {len(diff) - LONGEST_DIFF} more lines"]

    return "\n".join(diff)


def _without_additions(value, known_entities: dict, known_products: set):
    if isinstance(value, list):
        return [
            _without_additions(item, known_entities, known_products) for item in value
        ]

    if not isinstance(value, dict):
        return value

    result = {}

    for key, item in value.items():
        if key in ("entities", "changes"):
            item = {name: item[name] for name in item if name in known_entities}

        elif key == "still_available":
            item = [name for name in item if name in known_entities]

        elif key == "product_ids":
            item = [name for name in item if name in known_products]

        else:
            item = _without_additions(item, known_entities, known_products)

        result[key] = item

    return result


def _sorted_keys(value):
    if isinstance(value, dict):
        return {key: _sorted_keys(value[key]) for key in sorted(value)}

    if isinstance(value, list):
        return [_sorted_keys(item) for item in value]

    return value


def _values_of(name: str, value) -> Iterator:
    """Every value under a key called name, at any depth."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key == name:
                yield item

            else:
                yield from _values_of(name, item)

    elif isinstance(value, list):
        for item in value:
            yield from _values_of(name, item)


def _compact(value, lists: dict[str, list]):
    """value with its long lists replaced by a name, and added to lists."""
    if isinstance(value, dict):
        return {key: _compact(item, lists) for key, item in value.items()}

    if not isinstance(value, list):
        return value

    if len(value) <= LONGEST_INLINE_LIST or not all(
        isinstance(item, str) for item in value
    ):
        return [_compact(item, lists) for item in value]

    for name, known in lists.items():
        if known == value:
            return name

    name = f"<list {len(lists) + 1}>"
    lists[name] = value

    return name


def _expand(value, lists: dict[str, list]):
    if isinstance(value, dict):
        return {key: _expand(item, lists) for key, item in value.items()}

    if isinstance(value, list):
        return [_expand(item, lists) for item in value]

    return lists.get(value, value) if isinstance(value, str) else value


def _render_with_lists(result: dict) -> str:
    lists = {}
    compacted = _compact(result, lists)

    return _render(compacted | {"lists": lists})


def _render(value, indent: str = "") -> str:
    """JSON with each short value on a line of its own, such as a request. The
    two outer levels are always split, so that a diff shows what remains of them."""
    line = json.dumps(value, ensure_ascii=False)
    is_short = len(line) <= LINE_WIDTH and len(indent) >= 4

    if not isinstance(value, dict | list) or (
        is_short and len(value) <= LONGEST_INLINE_LIST
    ):
        return line

    inner = f"{indent}  "

    if isinstance(value, dict):
        items = [
            f"{json.dumps(key, ensure_ascii=False)}: {_render(item, inner)}"
            for key, item in value.items()
        ]
        opening, closing = "{}"

    else:
        items = [_render(item, inner) for item in value]
        opening, closing = "[]"

    body = ",\n".join(f"{inner}{item}" for item in items)

    return f"{opening}\n{body}\n{indent}{closing}"
