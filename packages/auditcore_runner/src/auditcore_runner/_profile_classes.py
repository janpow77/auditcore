"""Runner classes of the profile: JSON (German keys) to dataclass and back."""

from __future__ import annotations

from .profile import RunnerClass
from .profile_reader import Reader

JsonObject = dict[str, object]


def class_from_json(reader: Reader) -> RunnerClass:
    return RunnerClass(
        enabled=reader.flag("aktiv"),
        cpus=reader.integer("cpus"),
        memory_gb=reader.integer("speicher_gb"),
        max_instances=reader.integer("max_instanzen"),
        labels=reader.texts("labels"),
        cpu_shares=reader.integer("cpu_shares", 512),
        nice=reader.integer("nice", 10),
        io_weight=reader.integer("io_gewicht", 100),
        uv_cache_volume=reader.text("uv_cache_volume", ""),
        pip_lan_cache=reader.flag("pip_lan_cache", False),
        npm_cache_volume=reader.text("npm_cache_volume", ""),
        quiet_max=reader.integer("leise_max", -1),
        min_instances=reader.integer("min_instanzen", 0),
        vram_mb=reader.integer("vram_mb", 0),
        kind=reader.text("art", "cpu"),
    )


def class_to_json(runner_class: RunnerClass) -> JsonObject:
    return {
        "art": runner_class.kind,
        "aktiv": runner_class.enabled,
        "cpus": runner_class.cpus,
        "speicher_gb": runner_class.memory_gb,
        "min_instanzen": runner_class.min_instances,
        "max_instanzen": runner_class.max_instances,
        "leise_max": runner_class.quiet_max,
        "vram_mb": runner_class.vram_mb,
        "labels": list(runner_class.labels),
        "cpu_shares": runner_class.cpu_shares,
        "nice": runner_class.nice,
        "io_gewicht": runner_class.io_weight,
        "uv_cache_volume": runner_class.uv_cache_volume,
        **({"pip_lan_cache": True} if runner_class.pip_lan_cache else {}),
        **({"npm_cache_volume": runner_class.npm_cache_volume} if runner_class.npm_cache_volume else {}),
    }
