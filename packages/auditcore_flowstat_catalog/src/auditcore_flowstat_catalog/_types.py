"""Shape of the catalog data; the TypeScript package declares the same keys."""

from __future__ import annotations

from typing import NotRequired, TypedDict


class Family(TypedDict):
    """Colour family of a block."""

    id: str
    name: str
    color: str


class Group(TypedDict):
    """Section of the block palette, in display order."""

    id: str
    name: str


class Help(TypedDict):
    """Short usage advice."""

    whenToUse: str
    whenNotToUse: str


class KindRef(TypedDict):
    """Stored node kind a block stands for, narrowed by variant or parameter if shared."""

    kind: str
    variants: NotRequired[list[str]]
    whenParam: NotRequired[str]


class Option(TypedDict):
    """Selectable value of an ``enum`` field."""

    value: str | int | float | bool
    label: str


class Field(TypedDict):
    """Parameter of a block; ``variants`` limits it to these variants of its kinds."""

    name: str
    label: str
    type: str
    kinds: list[str]
    variants: NotRequired[list[str]]
    required: NotRequired[bool]
    unit: NotRequired[str]
    columnKinds: NotRequired[list[str]]
    options: NotRequired[list[Option]]
    open: NotRequired[list[str]]


class Block(TypedDict):
    """One block; ``open`` names the parts that are missing or incomplete."""

    id: str
    name: str
    family: str
    group: str
    symbol: str
    shape: str
    description: str
    help: NotRequired[Help]
    kinds: list[KindRef]
    fields: list[Field]
    open: list[str]


class Catalog(TypedDict):
    """The complete block description."""

    schema: str
    version: str
    families: list[Family]
    groups: list[Group]
    shapes: list[str]
    selectors: dict[str, list[str]]
    listSelectors: dict[str, str]
    blocks: list[Block]
