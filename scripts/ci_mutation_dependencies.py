"""Lokale, transitiv benötigte Pakete für die Mutationsumgebung bestimmen."""

from pathlib import Path

from ci_affected_packages import all_packages, internal_dependencies


def dependencies(root: Path, target: Path) -> list[Path]:
    packages = all_packages(root)
    if target not in {root, *packages.values()}:
        raise ValueError("Unbekanntes Paket")
    seen = {target}
    pending = [target]
    while pending:
        for name in internal_dependencies(pending.pop(), set(packages)):
            if packages[name] not in seen:
                pending.append(packages[name])
                seen.add(packages[name])
    return sorted(seen - {target})


if __name__ == "__main__":
    for directory in dependencies(Path(__file__).resolve().parents[1], Path.cwd()):
        print(directory)
