"""Read the catalog and find the blocks of a stored node."""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import cache
from importlib.resources import files
from typing import cast

from ._types import Block, Catalog, KindRef

CUSTOM_PREFIX = "custom:"
CUSTOM_KIND = "custom:*"


def _read(name: str) -> str:
    return files(__package__).joinpath("data", name).read_text(encoding="utf-8")


def load_catalog() -> Catalog:
    """Return the complete catalog; every call yields an independent copy."""
    return cast(Catalog, json.loads(_read("catalog.json")))


def load_schema() -> dict[str, object]:
    """Return the JSON schema of the catalog file."""
    return cast(dict[str, object], json.loads(_read("catalog-1.schema.json")))


@cache
def _shared() -> Catalog:
    return load_catalog()


def find_block(block_id: str) -> Block | None:
    """Return the block with this identifier, or ``None``."""
    return next((block for block in load_catalog()["blocks"] if block["id"] == block_id), None)


def block_ids_for_node(kind: str, params: Mapping[str, object] | None = None) -> tuple[str, ...]:
    """Return the ids of the blocks that describe a stored node.

    One id: the node is unambiguous. Several ids: the kind is shared and the
    parameters do not decide. No id: the kind is unknown.
    """
    catalog = _shared()
    values = params or {}
    wanted = CUSTOM_KIND if kind.startswith(CUSTOM_PREFIX) else kind
    refs = [
        (block["id"], ref)
        for block in catalog["blocks"]
        for ref in block["kinds"]
        if ref["kind"] == wanted
    ]
    variant = _variant(catalog, wanted, values)
    by_param = [entry for entry in refs if _param_is_set(entry[1], values)]
    by_variant = [entry for entry in refs if variant in entry[1].get("variants", [])]
    default = [entry for entry in refs if _is_default(entry[1])]
    return tuple(block_id for block_id, _ in by_param or by_variant or default or refs)


def _is_default(ref: KindRef) -> bool:
    return "variants" not in ref and "whenParam" not in ref


def _param_is_set(ref: KindRef, params: Mapping[str, object]) -> bool:
    return "whenParam" in ref and bool(params.get(ref["whenParam"]))


def _variant(catalog: Catalog, kind: str, params: Mapping[str, object]) -> str | None:
    """Selected variant, or ``None`` if the parameters do not name exactly one.

    A list parameter such as ``tests`` replaces the single selectors. Otherwise the
    first non-empty text counts, in the order the services read the parameters.
    """
    listed = params.get(catalog["listSelectors"].get(kind, ""))
    if listed:
        only = listed[0] if isinstance(listed, list) and len(listed) == 1 else None
        return only.lower() if isinstance(only, str) else None
    for name in catalog["selectors"].get(kind, []):
        value = params.get(name)
        if isinstance(value, str) and value:
            return value.lower()
    return None
