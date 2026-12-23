"""BuildKit-Dienst: Profil, Validierung, Zertifikate, docker-run-Argumente, Supervisor und Netzsperre."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import threading
import tomllib
from dataclasses import replace
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace

import jsonschema
import pytest

from auditcore_runner import buildkit, buildkit_certs, cli, commands_buildkit, install, install_buildkit, profile_io
from auditcore_runner.hardware import HostFacts
from auditcore_runner.profile import DEFAULT_BUILDKIT_EGRESS_HOSTS, BuildKit, Profile
from auditcore_runner.validation import validate, validate_buildkit

needs_openssl = pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl nicht installiert")


@pytest.fixture
def workstation() -> Profile:
    text = files("auditcore_runner").joinpath("data", "beispiele", "workstation-2gpu.json").read_text(encoding="utf-8")
    return profile_io.from_json(json.loads(text))


def with_buildkit(profile: Profile, **changes: object) -> Profile:
    """BuildKit an; die Klasse cpu-gross trägt das Label docker-build."""
    gross = profile.classes["cpu-gross"]
    classes = {**profile.classes, "cpu-gross": replace(gross, labels=(*gross.labels, "docker-build"))}
    settings = replace(BuildKit(enabled=True), **changes)  # type: ignore[arg-type]
    return replace(profile, classes=classes, buildkit=settings)


def schema() -> dict[str, object]:
    text = files("auditcore_runner").joinpath("data", "schemas", "profil.schema.json").read_text(encoding="utf-8")
    loaded: dict[str, object] = json.loads(text)
    return loaded


# --- Profil und Migration -------------------------------------------------------------------------


def test_profile_without_block_keeps_service_off(workstation: Profile) -> None:
    """Profile vor 0.1.18 (Schema 3 ohne ``buildkit``) lesen sich unverändert: Dienst aus."""
    data = profile_io.to_json(workstation)
    assert "buildkit" not in data, "Standard wird nicht geschrieben"
    loaded = profile_io.from_json(data)
    assert loaded.buildkit == BuildKit()
    assert not loaded.buildkit.enabled and loaded.buildkit_classes() == []
    assert data["schema"] == "auditcore-runner/profil/3"


def test_content_hash_unchanged_without_buildkit(workstation: Profile) -> None:
    """Profile ohne BuildKit behalten Text und Hash älterer Fassungen (kein neuer Block)."""
    data = profile_io.to_json(workstation)
    old = {k: v for k, v in data.items() if k not in {"version", "aenderung"}}
    expected = hashlib.sha256(json.dumps(old, sort_keys=True).encode()).hexdigest()[:16]
    assert profile_io.content_hash(workstation) == expected
    assert profile_io.content_hash(profile_io.from_json(data)) == expected
    assert profile_io.content_hash(with_buildkit(workstation)) != expected


def test_round_trip_and_schema(workstation: Profile) -> None:
    profile = with_buildkit(workstation, cache_gb=120, port=2345, uid=62000, egress_hosts=("ghcr.io",))
    data = profile_io.to_json(profile)
    jsonschema.validate(data, schema())
    again = profile_io.from_json(json.loads(profile_io.dumps(profile)))
    assert again.buildkit == profile.buildkit
    assert data["buildkit"] == {
        **data["buildkit"],  # type: ignore[dict-item]
        "aktiv": True,
        "cache_gb": 120,
        "port": 2345,
        "uid": 62000,
        "subuid": 400000,
        "egress_hosts": ["ghcr.io"],
    }


def test_older_schema_versions_migrate_with_buildkit_defaults() -> None:
    old = {
        "schema": "auditcore-runner/profil/1",
        "rechner": "alt",
        "repo": "owner/repo",
        "image": "auditcore-runner:local",
        "reserve": {"cpus": 2, "speicher_gb": 4},
        "klassen": {"cpu": {"aktiv": True, "cpus": 2, "speicher_gb": 4, "max_instanzen": 1, "labels": ["self-hosted"]}},
    }
    profile = profile_io.from_json(old)
    assert profile.buildkit == BuildKit() and profile.classes["cpu"].kind == "cpu"


def test_partial_block_fills_defaults(workstation: Profile) -> None:
    data = profile_io.to_json(workstation)
    data["buildkit"] = {"aktiv": True, "cache_gb": 30}
    loaded = profile_io.from_json(data)
    assert loaded.buildkit.cache_gb == 30 and loaded.buildkit.port == 1234
    assert loaded.buildkit.egress_hosts == DEFAULT_BUILDKIT_EGRESS_HOSTS


def test_wrong_types_name_the_field(workstation: Profile) -> None:
    data = profile_io.to_json(workstation)
    data["buildkit"] = {"aktiv": "ja"}
    with pytest.raises(profile_io.ProfileFormatError, match="buildkit.aktiv"):
        profile_io.from_json(data)


def test_image_is_pinned_by_digest_for_known_versions() -> None:
    assert BuildKit().image_ref().startswith("moby/buildkit:v0.35.1-rootless@sha256:")
    assert BuildKit(version="9.9.9").image_ref() == "moby/buildkit:v9.9.9-rootless"
    assert BuildKit(image="registry.example/buildkit:x").image_ref() == "registry.example/buildkit:x"
    assert BuildKit().endpoint == "tcp://auditcore-buildkit:1234"


def test_default_address_is_last_host_of_subnet(workstation: Profile) -> None:
    assert workstation.buildkit_address() == "172.30.250.254"
    small = replace(workstation, network=replace(workstation.network, subnet="10.9.8.0/28"))
    assert small.buildkit_address() == "10.9.8.14"
    fixed = with_buildkit(workstation, address="172.30.250.20")
    assert fixed.buildkit_address() == "172.30.250.20"


# --- Validierung ----------------------------------------------------------------------------------


def test_valid_buildkit_profile(workstation: Profile, workstation_facts: HostFacts) -> None:
    assert validate(with_buildkit(workstation), workstation_facts) == []


def test_label_without_service_is_reported(workstation: Profile, workstation_facts: HostFacts) -> None:
    profile = replace(with_buildkit(workstation), buildkit=BuildKit())
    assert "buildkit.aktiv" in {p.field for p in validate(profile, workstation_facts)}


def test_service_without_class_is_reported(workstation: Profile, workstation_facts: HostFacts) -> None:
    profile = replace(workstation, buildkit=BuildKit(enabled=True))
    assert "buildkit.label" in {p.field for p in validate(profile, workstation_facts)}


@pytest.mark.parametrize(
    "address",
    ["172.30.250.1", "172.30.250.255", "172.30.250.0", "10.0.0.5", "kein", "172.30.250.20", "172.30.250.0254", " 172.30.250.254"],
)  # fmt: skip
def test_address_must_be_free_host_in_subnet(workstation: Profile, workstation_facts: HostFacts, address: str) -> None:
    profile = with_buildkit(workstation, address=address)
    assert "buildkit.adresse" in {p.field for p in validate(profile, workstation_facts)}


def test_dynamic_range_is_lower_half(workstation: Profile) -> None:
    assert workstation.dynamic_range() == ""
    assert with_buildkit(workstation).dynamic_range() == "172.30.250.0/25"
    small = with_buildkit(replace(workstation, network=replace(workstation.network, subnet="10.9.8.0/28")))
    assert small.dynamic_range() == "10.9.8.0/29" and small.buildkit_address() == "10.9.8.14"


def test_network_is_created_with_ip_range(workstation: Profile) -> None:
    (step,) = install.docker_steps(with_buildkit(workstation), True, False, present=lambda image: True)
    assert "--ip-range 172.30.250.0/25" in step.text()
    (plain,) = install.docker_steps(workstation, has_image=True, has_network=False, present=lambda image: False)
    assert "--ip-range" not in plain.text()


def test_install_pulls_buildkit_image_first(workstation: Profile) -> None:
    asked: list[str] = []

    def missing(image: str) -> bool:
        asked.append(image)
        return False

    steps = [s.text() for s in install.docker_steps(with_buildkit(workstation), True, True, present=missing)]
    assert steps == [f"docker pull {BuildKit().image_ref()}"] and asked == [BuildKit().image_ref()]
    assert install.docker_steps(with_buildkit(workstation), True, True, present=lambda image: True) == []
    assert install.docker_steps(workstation, True, True, present=missing) == []


@pytest.mark.parametrize("name", ["bk.local", "Buildkit", "bk_x", "-bk", "a" * 64])
def test_name_must_be_dns_label(workstation: Profile, workstation_facts: HostFacts, name: str) -> None:
    fields = {p.field for p in validate(with_buildkit(workstation, name=name), workstation_facts)}
    assert "buildkit.name" in fields


def test_unknown_version_needs_pinned_image(workstation: Profile, workstation_facts: HostFacts) -> None:
    """Versionen ohne Digest im Paket liefen sonst mit veränderlichem Tag."""

    def fields(**changes: object) -> set[str]:
        return {p.field for p in validate(with_buildkit(workstation, **changes), workstation_facts)}

    assert "buildkit.version" in fields(version="9.9.9")
    pinned = "registry.example/buildkit:v9.9.9-rootless@sha256:" + "b" * 64
    assert "buildkit.version" not in fields(version="9.9.9", image=pinned)
    assert "buildkit.version" not in fields()


def test_custom_image_needs_digest(workstation: Profile, workstation_facts: HostFacts) -> None:
    def fields(image: str) -> set[str]:
        return {p.field for p in validate(with_buildkit(workstation, image=image), workstation_facts)}

    assert "buildkit.image" in fields("registry.example/buildkit:v0.35.1-rootless")
    assert "buildkit.image" not in fields("registry.example/buildkit:v0.35.1-rootless@sha256:" + "a" * 64)


@pytest.mark.parametrize(("uid", "subuid"), [(1000, 400000), (400100, 400000), (61000, 50000)])
def test_service_ids(workstation: Profile, workstation_facts: HostFacts, uid: int, subuid: int) -> None:
    profile = with_buildkit(workstation, uid=uid, subuid=subuid)
    assert {p.field for p in validate(profile, workstation_facts)} & {"buildkit.uid", "buildkit.subuid"}


def test_ranges_and_names(workstation: Profile, workstation_facts: HostFacts) -> None:
    profile = with_buildkit(
        workstation,
        version="latest",
        name="bk.local",
        port=0,
        cache_gb=1,
        apparmor="kein profil",
        egress_hosts=("nicht gültig",),
    )
    fields = {p.field for p in validate(profile, workstation_facts)}
    assert {
        "buildkit.version",
        "buildkit.name",
        "buildkit.port",
        "buildkit.cache_gb",
        "buildkit.apparmor",
        "buildkit.egress_hosts",
    } <= fields
    no_network = replace(profile, network=replace(profile.network, enabled=False, firewall_required=False))
    assert "buildkit.aktiv" in {p.field for p in validate(no_network, workstation_facts)}


# --- Zertifikate ----------------------------------------------------------------------------------


def _openssl(*args: str) -> str:
    return subprocess.run(["openssl", *args], capture_output=True, text=True, check=True).stdout


@needs_openssl
def test_certificates_are_created_once_and_verify(workstation: Profile) -> None:
    profile = with_buildkit(workstation)
    assert buildkit.ensure_certificates(profile) == ["ca", "server", "client"]
    assert buildkit.certificates_ready()
    assert buildkit.ensure_certificates(profile) == []
    ca = str(buildkit.ca_dir() / "ca.pem")
    for directory in (buildkit.server_dir(), buildkit.client_dir()):
        _openssl("verify", "-CAfile", ca, str(directory / "cert.pem"))
        assert (directory / "ca.pem").read_text() == Path(ca).read_text()
    san = _openssl("x509", "-in", str(buildkit.server_dir() / "cert.pem"), "-noout", "-ext", "subjectAltName")
    assert buildkit.san_entries(san) == {"DNS:auditcore-buildkit", "IP Address:172.30.250.254"}
    # Kurze Laufzeit: 30 Tage, Erneuerung unter 14 Tagen Rest.
    assert buildkit_certs.LEAF_DAYS == 30 and buildkit_certs.RENEW_SECONDS == 14 * 24 * 3600
    _openssl("x509", "-in", str(buildkit.server_dir() / "cert.pem"), "-noout", "-checkend", str(29 * 24 * 3600))
    with pytest.raises(subprocess.CalledProcessError):
        _openssl("x509", "-in", str(buildkit.client_dir() / "cert.pem"), "-noout", "-checkend", str(31 * 24 * 3600))
    usage = _openssl("x509", "-in", str(buildkit.client_dir() / "cert.pem"), "-noout", "-ext", "extendedKeyUsage")
    assert "Client Authentication" in usage


@needs_openssl
def test_certificate_permissions(workstation: Profile) -> None:
    buildkit.ensure_certificates(with_buildkit(workstation))

    def mode(path: Path) -> int:
        return stat.S_IMODE(path.stat().st_mode)

    assert mode(buildkit.base_dir()) == 0o700 and mode(buildkit.ca_dir()) == 0o700
    assert mode(buildkit.ca_dir() / "ca-key.pem") == 0o600
    # Eingehängte Ordner müssen für andere UIDs im Container lesbar sein.
    assert mode(buildkit.client_dir()) == 0o755 and mode(buildkit.client_dir() / "key.pem") == 0o644
    assert not list(buildkit.base_dir().glob("buildkit-*")), "Arbeitsordner aufgeräumt"


@needs_openssl
def test_address_change_renews_only_the_server(workstation: Profile) -> None:
    buildkit.ensure_certificates(with_buildkit(workstation))
    client = (buildkit.client_dir() / "cert.pem").read_text()
    assert buildkit.ensure_certificates(with_buildkit(workstation, address="172.30.250.200")) == ["server"]
    assert (buildkit.client_dir() / "cert.pem").read_text() == client


def test_san_entries_are_parsed_exactly() -> None:
    text = "X509v3 Subject Alternative Name: \n    DNS:auditcore-buildkit2, IP Address:172.30.250.254\n"
    assert buildkit.san_entries(text) == {"DNS:auditcore-buildkit2", "IP Address:172.30.250.254"}
    assert "DNS:auditcore-buildkit" not in buildkit.san_entries(text)


@needs_openssl
def test_similar_name_renews_the_server(workstation: Profile) -> None:
    """Teilstring genügt nicht: Zertifikat für ``…-buildkit2`` passt nicht zu ``…-buildkit``."""
    buildkit.ensure_certificates(with_buildkit(workstation, name="auditcore-buildkit2"))
    assert buildkit.ensure_certificates(with_buildkit(workstation)) == ["server"]
    assert buildkit.ensure_certificates(with_buildkit(workstation, address="172.30.250.25")) == ["server"]


@pytest.mark.parametrize(
    "changes",
    [{"name": "bk\nsubjectAltName=DNS:evil"}, {"name": "bk,DNS:evil"}, {"address": "172.30.250.254,DNS:evil"}],
)
def test_server_names_are_checked_strictly(workstation: Profile, changes: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="buildkit"):
        buildkit.ensure_certificates(with_buildkit(workstation, **changes))
    assert not (buildkit.server_dir() / "cert.pem").exists()


@needs_openssl
def test_parallel_renewal_is_serialized(workstation: Profile) -> None:
    """Timer und ExecStartPre gleichzeitig: Sperre, eindeutige Zwischennamen, am Ende ein gültiges Paar."""
    profile = with_buildkit(workstation)
    results: list[list[str]] = []
    errors: list[BaseException] = []

    def run() -> None:
        try:
            results.append(buildkit.ensure_certificates(profile))
        except BaseException as error:  # pragma: no cover - nur bei Fehlern
            errors.append(error)

    threads = [threading.Thread(target=run) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not errors
    assert sorted(results, key=len) == [[], [], [], ["ca", "server", "client"]]
    ca = str(buildkit.ca_dir() / "ca.pem")
    for directory in (buildkit.server_dir(), buildkit.client_dir()):
        _openssl("verify", "-CAfile", ca, str(directory / "cert.pem"))
        assert not [p.name for p in directory.iterdir() if p.name.startswith(".")], "keine Zwischendateien"
    assert (buildkit.base_dir() / ".lock").is_file()


def _public_key(path: Path, kind: str) -> str:
    args = ["x509", "-in", str(path), "-noout", "-pubkey"] if kind == "cert" else ["pkey", "-in", str(path), "-pubout"]
    return _openssl(*args)


@needs_openssl
def test_pair_is_swapped_atomically(workstation: Profile) -> None:
    """Schlüssel und Zertifikat wechseln gemeinsam über den Symlink ``aktuell``; alte Paare werden aufgeräumt."""
    profile = with_buildkit(workstation)
    directory = buildkit.client_dir()
    # Altbestand mit einfachen Dateien (Stand 87a59149) wird übernommen.
    directory.mkdir(parents=True)
    for name in buildkit_certs.PAIR_FILES:
        (directory / name).write_text("alt")
    for _ in range(3):
        buildkit.ensure_certificates(profile, renew=True)
    for name in buildkit_certs.PAIR_FILES:
        assert (directory / name).is_symlink() and os.readlink(directory / name) == f"aktuell/{name}"
    assert os.readlink(directory / "aktuell").startswith("paar-")
    assert len(list(directory.glob("paar-*"))) == 2, "aktuelles und vorheriges Paar"
    assert _public_key(directory / "cert.pem", "cert") == _public_key(directory / "key.pem", "key")
    assert not [p.name for p in directory.iterdir() if p.name.startswith(".")]
    assert stat.S_IMODE((directory / "key.pem").stat().st_mode) == 0o644


@needs_openssl
def test_rotation(workstation: Profile) -> None:
    profile = with_buildkit(workstation)
    buildkit.ensure_certificates(profile)
    ca = (buildkit.ca_dir() / "ca.pem").read_text()
    assert buildkit.ensure_certificates(profile, renew=True) == ["server", "client"]
    assert (buildkit.ca_dir() / "ca.pem").read_text() == ca
    assert buildkit.ensure_certificates(profile, renew_ca=True) == ["ca", "server", "client"]
    assert (buildkit.ca_dir() / "ca.pem").read_text() != ca
    _openssl("verify", "-CAfile", str(buildkit.ca_dir() / "ca.pem"), str(buildkit.client_dir() / "cert.pem"))


@needs_openssl
def test_foreign_certificate_is_replaced(workstation: Profile) -> None:
    profile = with_buildkit(workstation)
    buildkit.ensure_certificates(profile)
    foreign = buildkit.client_dir() / "cert.pem"
    _openssl(
        "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
        "-keyout", str(buildkit.client_dir() / "key.pem"), "-out", str(foreign), "-days", "30", "-subj", "/CN=fremd",
    )  # fmt: skip
    assert buildkit.ensure_certificates(profile) == ["client"]


@needs_openssl
def test_cli_certificates(workstation: Profile, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "profil.json"
    profile_io.save(with_buildkit(workstation), path)
    assert cli.main(["--profil", str(path), "buildkit", "zertifikate"]) == 0
    assert "erneuert: ca, server, client" in capsys.readouterr().out
    assert cli.main(["--profil", str(path), "buildkit", "zertifikate", "--still"]) == 0
    assert capsys.readouterr().out == ""
    assert cli.main(["--profil", str(path), "buildkit", "runner-argumente", "cpu-gross"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert f"{buildkit.client_dir()}:/run/auditcore/buildkit:ro" in lines
    assert cli.main(["--profil", str(path), "buildkit", "anzeigen"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["klassen"] == ["cpu-gross"] and shown["adresse"] == "172.30.250.254"


# --- docker run ------------------------------------------------------------------------------------


def test_service_run_arguments(workstation: Profile) -> None:
    profile = with_buildkit(workstation, cache_gb=60)
    args = buildkit.run_args(profile)
    text = " ".join(args)
    assert args[:3] == ["docker", "run", "--rm"]
    assert "--network auditcore-ci --ip 172.30.250.254" in text
    assert "--user 61000:61000 --cap-drop ALL --cap-add SETUID --cap-add SETGID" in text
    assert "apparmor=rootlesskit" in text and "systempaths=unconfined" in text
    assert "unconfined" not in text.replace("systempaths=unconfined", ""), "seccomp nur mit eigenem Profil"
    assert f"seccomp={buildkit.seccomp_profile()}" in args
    assert "--privileged" not in args and "docker.sock" not in text and "no-new-privileges" not in text
    assert f"{buildkit.server_dir()}:/certs:ro" in args
    assert "auditcore-runner-buildkit:/home/user/.local/share/buildkit:nocopy" in args
    assert "/run/user/1000:uid=61000,gid=61000,mode=0700" in args
    for name in ("passwd", "group", "subuid", "subgid"):
        assert f"{buildkit.service_dir() / name}:/etc/{name}:ro" in args
    assert f"{buildkit.service_dir() / 'buildkitd.toml'}:/etc/buildkit/buildkitd.toml:ro" in args
    assert args[-3:] == [BuildKit().image_ref(), "--config", "/etc/buildkit/buildkitd.toml"]
    assert "--oci-worker-no-process-sandbox" not in args
    unconfined = with_buildkit(workstation, apparmor="")
    assert "apparmor=unconfined" in buildkit.run_args(unconfined)


def test_seccomp_profile_extends_docker_default() -> None:
    """Standard verweigert, erlaubt nur die Namensraum-/Mount-/Keyring-Aufrufe zusätzlich (kein unconfined)."""
    data = json.loads(buildkit.seccomp_profile().read_text(encoding="utf-8"))
    assert data["defaultAction"] == "SCMP_ACT_ERRNO"
    extra = data["syscalls"][-1]
    assert extra["action"] == "SCMP_ACT_ALLOW" and "includes" not in extra and "args" not in extra
    assert {"unshare", "mount", "umount2", "setns", "pivot_root", "keyctl", "clone"} <= set(extra["names"])
    allowed = {
        n for s in data["syscalls"] if s["action"] == "SCMP_ACT_ALLOW" and not s.get("includes") for n in s["names"]
    }
    for forbidden in ("bpf", "perf_event_open", "kexec_load", "init_module", "open_by_handle_at", "reboot", "swapon"):
        assert forbidden not in allowed


def test_buildkitd_toml(workstation: Profile) -> None:
    config = tomllib.loads(buildkit.buildkitd_toml(with_buildkit(workstation, cache_gb=60, port=2345)))
    assert config["grpc"]["address"] == ["tcp://0.0.0.0:2345"]
    assert config["grpc"]["tls"] == {"cert": "/certs/cert.pem", "key": "/certs/key.pem", "ca": "/certs/ca.pem"}
    assert config["history"] == {"maxAge": 3600, "maxEntries": 0}
    worker = config["worker"]["oci"]
    assert worker["gc"] is True
    assert (worker["reservedSpace"], worker["maxUsedSpace"], worker["minFreeSpace"]) == ("6000MB", "60000MB", "20000MB")
    assert config["dns"]["nameservers"] == ["127.0.0.11"]


def test_service_files(workstation: Profile) -> None:
    profile = with_buildkit(workstation, uid=62000, subuid=500000)
    buildkit.write_service_files(profile)
    directory = buildkit.service_dir()
    assert "user:x:62000:62000::/home/user:/bin/sh" in (directory / "passwd").read_text()
    assert (directory / "subuid").read_text() == "user:500000:65536\n" == (directory / "subgid").read_text()
    assert stat.S_IMODE((directory / "passwd").stat().st_mode) == 0o644
    before = (directory / "buildkitd.toml").stat().st_mtime_ns
    buildkit.write_service_files(profile)
    assert (directory / "buildkitd.toml").stat().st_mtime_ns == before, "unverändert nicht neu schreiben"
    assert not [p for p in directory.iterdir() if p.name.startswith(".")]


class FakeDocker:
    def __init__(self, owner: str, content: str = "") -> None:
        self.owner, self.content, self.calls = owner, content, []  # type: ignore[var-annotated]

    def __call__(self, *args: str) -> subprocess.CompletedProcess[str]:
        self.calls.append(args)
        out = (
            {"stat": self.owner, "ls": self.content}.get(args[args.index("--entrypoint") + 1], "")
            if "--entrypoint" in args
            else ""
        )
        return subprocess.CompletedProcess(args, 0, out, "")


@pytest.mark.parametrize(
    ("owner", "content", "recreated", "removed"),
    [("61000:61000", "x", False, False), ("0:0", "", True, False), ("1000:1000", "runc-overlayfs", True, True)],
)  # fmt: skip
def test_prepare_volume(
    workstation: Profile, monkeypatch: pytest.MonkeyPatch, owner: str, content: str, recreated: bool, removed: bool
) -> None:
    fake = FakeDocker(owner, content)
    monkeypatch.setattr(buildkit, "_docker", fake)
    assert buildkit.prepare_volume(with_buildkit(workstation)) is recreated
    commands = [" ".join(c) for c in fake.calls]
    assert any("volume rm auditcore-runner-buildkit" in c for c in commands) is removed
    for command in commands:
        if command.startswith("run"):
            assert ":nocopy" in command and "--network none" in command and "--cap-drop ALL" in command
    if recreated:
        assert "--cap-add CHOWN" in commands[-1] and "--entrypoint chown" in commands[-1]
        assert commands[-1].endswith("61000:61000 /home/user/.local/share/buildkit")


def test_prepare_volume_stops_when_listing_fails(workstation: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """Scheitert ``ls``, gilt das Volume nicht als leer: Abbruch statt chown auf fremdem Inhalt."""
    calls: list[tuple[str, ...]] = []

    def fake(*args: str) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        entry = args[args.index("--entrypoint") + 1] if "--entrypoint" in args else ""
        if entry == "ls":
            return subprocess.CompletedProcess(args, 1, "", "ls: Permission denied")
        return subprocess.CompletedProcess(args, 0, "1000:1000" if entry == "stat" else "", "")

    monkeypatch.setattr(buildkit, "_docker", fake)
    with pytest.raises(RuntimeError, match="Cache-Volume lesen: ls: Permission denied"):
        buildkit.prepare_volume(with_buildkit(workstation))
    assert not any(c[:2] == ("volume", "rm") or "chown" in c for c in calls)

    def stat_fails(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 125, "", "Unable to find image")

    monkeypatch.setattr(buildkit, "_docker", stat_fails)
    with pytest.raises(RuntimeError, match="Cache-Volume prüfen"):
        buildkit.prepare_volume(with_buildkit(workstation))


def test_service_command_validates_first(
    workstation: Profile, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Ungültiges Profil: Meldung ohne Traceback, keine Zertifikate, kein Container."""
    path = tmp_path / "profil.json"
    profile_io.save(with_buildkit(workstation, address="172.30.250.20"), path)
    assert cli.main(["--profil", str(path), "buildkit", "dienst"]) == 1
    assert cli.main(["--profil", str(path), "buildkit", "zertifikate"]) == 1
    err = capsys.readouterr().err
    assert "Fehler buildkit.adresse" in err and "Traceback" not in err
    assert not buildkit.server_dir().exists()
    profile_io.save(workstation, path)
    assert cli.main(["--profil", str(path), "buildkit", "dienst"]) == 1
    assert "buildkit.aktiv" in capsys.readouterr().err
    assert validate_buildkit(with_buildkit(workstation)) == []


def test_service_errors_without_traceback(
    workstation: Profile, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(profile: Profile, renew: bool = False, renew_ca: bool = False) -> list[str]:
        raise RuntimeError("openssl req: kaputt")

    monkeypatch.setattr(buildkit, "ensure_certificates", broken)
    assert commands_buildkit.prepare_service(with_buildkit(workstation)) is None
    assert capsys.readouterr().err.strip() == "Fehler: openssl req: kaputt"


@needs_openssl
def test_runner_arguments_only_for_labelled_classes(workstation: Profile) -> None:
    profile = with_buildkit(workstation)
    with pytest.raises(FileNotFoundError, match="Client-Zertifikate"):
        buildkit.runner_args(profile, "cpu-gross")
    buildkit.ensure_certificates(profile)
    args = buildkit.runner_args(profile, "cpu-gross")
    assert args[:2] == ["--volume", f"{buildkit.client_dir()}:/run/auditcore/buildkit:ro"]
    assert "AUDITCORE_BUILDKIT_ENDPOINT=tcp://auditcore-buildkit:1234" in args
    assert "AUDITCORE_BUILDKIT_CERTS=/run/auditcore/buildkit" in args
    assert buildkit.runner_args(profile, "gpu-16gb") == []
    assert buildkit.runner_args(replace(profile, buildkit=BuildKit()), "cpu-gross") == []


# --- Supervisor ------------------------------------------------------------------------------------


def _supervisor_function(name: str) -> str:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    return f"{name}() {{" + script.split(f"\n{name}() {{", 1)[1].split("\n}", 1)[0] + "\n}"


@pytest.mark.skipif(shutil.which("bash") is None, reason="Bash fehlt")
@pytest.mark.parametrize(
    ("active", "program", "expected"),
    [
        ("true", "printf -- '--volume\\n/a b:/run/auditcore/buildkit:ro\\n--env\\nX=1\\n'", "[--volume][/a b:/run/auditcore/buildkit:ro][--env][X=1]"),
        ("true", "echo 'Client-Zertifikate fehlen' >&2; return 2", ""),
        ("false", "echo darf-nicht-laufen", ""),
    ],
)  # fmt: skip
def test_supervisor_appends_buildkit_arguments(tmp_path: Path, active: str, program: str, expected: str) -> None:
    harness = (
        _supervisor_function("buildkit_args")
        + f"""
CLASS=cpu-gross
cfg() {{ echo {active}; }}
fake_program() {{ [[ "$1 $2 $3" == "buildkit runner-argumente cpu-gross" ]] || return 9; {program}; }}
PROGRAM=fake_program
log() {{ echo "$*" > log; }}
args=()
buildkit_args
printf '[%s]' "${{args[@]}}" > args
"""
    )
    subprocess.run(["bash", "-euc", harness], cwd=tmp_path, timeout=5, check=True)
    assert (tmp_path / "args").read_text() == (expected or "[]")
    if "fehlen" in program:
        assert (tmp_path / "log").read_text().strip() == "ohne BuildKit-Zugang: Client-Zertifikate fehlen"


def test_container_args_calls_buildkit_last() -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    body = _supervisor_function("container_args")
    assert body.rstrip().endswith("buildkit_args\n}")
    assert "docker.sock" not in script


# --- Netzsperre und Units --------------------------------------------------------------------------


def test_firewall_without_buildkit_has_no_rules(workstation: Profile) -> None:
    script = install.render_firewall(workstation)["auditcore-ci-firewall.sh"]
    assert 'BUILDKIT_IP=""' in script and "BUILDKIT_HOSTS=()" in script


def test_firewall_with_buildkit_allowlist(workstation: Profile) -> None:
    profile = with_buildkit(workstation)
    profile = replace(profile, network=replace(profile.network, egress="allowlist"))
    script = install.render_firewall(profile)["auditcore-ci-firewall.sh"]
    assert 'BUILDKIT_IP="172.30.250.254"' in script and 'BUILDKIT_PORT="1234"' in script
    assert 'BUILDKIT_SET="auditcore-ci-buildkit"' in script
    hosts = script.split("BUILDKIT_HOSTS=(", 1)[1].split(")", 1)[0].split()
    for host in ("ghcr.io", "registry-1.docker.io", "deb.debian.org", "index.crates.io", "files.pythonhosted.org"):
        assert host in hosts
    # Reihenfolge: eigener Zugang vor der Sperre privater Netze, eigene Liste vor der Runner-Liste.
    access = script.index('-d "$BUILDKIT_IP" -p tcp --dport "$BUILDKIT_PORT" -j RETURN')
    private = script.index('for net in "${BLOCKED[@]}"; do\n    iptables -A')
    own = script.index('--match-set "$BUILDKIT_SET" dst -j RETURN')
    runners = script.index('--match-set "$EGRESS_SET" dst -j RETURN')
    assert access < private < own < runners


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck nicht installiert")
def test_buildkit_firewall_passes_shellcheck(workstation: Profile, tmp_path: Path) -> None:
    profile = with_buildkit(workstation)
    profile = replace(profile, network=replace(profile.network, egress="allowlist"))
    script = tmp_path / "fw.sh"
    script.write_text(install.render_firewall(profile)["auditcore-ci-firewall.sh"], encoding="utf-8")
    result = subprocess.run(["shellcheck", str(script)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout


def test_units_only_when_enabled(workstation: Profile, tmp_path: Path) -> None:
    names = {c.path.name for c in install.plan(workstation, tmp_path / "p.json")}
    assert not any("buildkit" in name for name in names)
    changes = install.plan(with_buildkit(workstation), tmp_path / "p.json")
    units = {c.path.name: c.new for c in changes if "buildkit" in c.path.name}
    assert set(units) == {
        "auditcore-runner-buildkit.service",
        "auditcore-runner-buildkit-zertifikate.service",
        "auditcore-runner-buildkit-zertifikate.timer",
    }
    service = units["auditcore-runner-buildkit.service"]
    assert "buildkit zertifikate --still\n" in service and "buildkit dienst" in service
    assert "docker rm -f auditcore-buildkit" in service and "docker stop --time 30 auditcore-buildkit" in service
    assert "--neustart" in units["auditcore-runner-buildkit-zertifikate.service"]
    for text in units.values():
        assert "${" not in text


def test_steps_start_service_before_runners(workstation: Profile) -> None:
    steps = [s.text() for s in install.instance_steps(with_buildkit(workstation))]
    service = steps.index("systemctl --user enable --now auditcore-runner-buildkit.service")
    first_runner = next(i for i, s in enumerate(steps) if "auditcore-runner-cpu-gross@" in s)
    assert service < first_runner
    assert "systemctl --user enable --now auditcore-runner-buildkit-zertifikate.timer" in steps
    assert not any("buildkit" in s.text() for s in install.instance_steps(workstation))


def test_hints_name_endpoint_and_firewall(
    workstation: Profile, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    restriction = tmp_path / "restrict"
    restriction.write_text("1\n")
    monkeypatch.setattr(install_buildkit, "USERNS_RESTRICTION", restriction)
    monkeypatch.setattr(install_buildkit, "APPARMOR_DIR", tmp_path / "apparmor")
    profile = with_buildkit(workstation)
    found = " ".join(install.hints(profile, ip_range=lambda name: None))
    assert "tcp://auditcore-buildkit:1234" in found and "rootlesskit fehlt" in found
    assert "Netzsperre erneut" in found and "vergibt Adressen" not in found
    assert not any("BuildKit" in hint for hint in install.hints(workstation, ip_range=lambda name: ""))
    # Vorhandenes Netz ohne eingeschränkten Bereich: Hinweis zum Neuanlegen.
    old = " ".join(install.hints(profile, ip_range=lambda name: ""))
    assert "vergibt Adressen aus dem ganzen Subnetz" in old and "docker network rm auditcore-ci" in old
    assert "vergibt Adressen" not in " ".join(install.hints(profile, ip_range=lambda name: "172.30.250.0/25"))


def test_host_id_conflicts_check_groups_and_range(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """GID der Dienst-UID und Host-Kennungen im Subuid-Bereich zählen ebenfalls."""
    user = SimpleNamespace(pw_name="dienst", pw_uid=400500)
    group = SimpleNamespace(gr_name="medien", gr_gid=61000)
    monkeypatch.setattr(install_buildkit.pwd, "getpwuid", lambda uid: (_ for _ in ()).throw(KeyError(uid)))
    monkeypatch.setattr(install_buildkit.pwd, "getpwall", lambda: [user])
    monkeypatch.setattr(
        install_buildkit.grp, "getgrgid", lambda gid: group if gid == 61000 else (_ for _ in ()).throw(KeyError)
    )
    monkeypatch.setattr(
        install_buildkit.grp, "getgrall", lambda: [group, SimpleNamespace(gr_name="bau", gr_gid=465535)]
    )
    found = " | ".join(install_buildkit.host_id_conflicts(61000, 400000, ()))
    assert "GID 61000 gehört auf dem Host der Gruppe medien" in found
    assert "Bereich 400000–465535 enthält Kennungen des Hosts (dienst, Gruppe bau)" in found
    monkeypatch.setattr(install_buildkit.pwd, "getpwall", lambda: [SimpleNamespace(pw_name="x", pw_uid=465536)])
    monkeypatch.setattr(install_buildkit.grp, "getgrall", lambda: [])
    monkeypatch.setattr(install_buildkit.grp, "getgrgid", lambda gid: (_ for _ in ()).throw(KeyError(gid)))
    assert install_buildkit.host_id_conflicts(61000, 400000, ()) == []


def test_timeouts_are_reported_without_traceback(
    workstation: Profile, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def slow(*args: object, **kwargs: object) -> list[str]:
        raise subprocess.TimeoutExpired("openssl", 60)

    path = tmp_path / "profil.json"
    profile_io.save(with_buildkit(workstation), path)
    monkeypatch.setattr(buildkit, "ensure_certificates", slow)
    assert cli.main(["--profil", str(path), "buildkit", "zertifikate"]) == 1
    assert "timed out" in capsys.readouterr().err

    def hanging(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired("systemctl", 120)

    monkeypatch.setattr(commands_buildkit.subprocess, "run", hanging)
    assert commands_buildkit._restart_service() == 1
    assert "systemctl --user try-restart auditcore-runner-buildkit.service" in capsys.readouterr().err


def test_host_id_conflicts(tmp_path: Path) -> None:
    subuid = tmp_path / "subuid"
    subuid.write_text("janpow:100000:65536\nkaputt\n")
    assert install_buildkit.host_id_conflicts(61000, 400000, (subuid,)) == []
    assert any("janpow" in c for c in install_buildkit.host_id_conflicts(61000, 150000, (subuid,)))
    assert any("janpow" in c for c in install_buildkit.host_id_conflicts(120000, 400000, (subuid,)))
    assert any("UID 0 gehört" in c for c in install_buildkit.host_id_conflicts(0, 400000, (subuid,)))


@pytest.mark.skipif(not shutil.which("bash") or not shutil.which("jq"), reason="Bash oder jq fehlt")
@pytest.mark.parametrize(("quota", "workers"), [("0.5", 1), ("1", 1), ("2", 2), ("3.9", 3), ("8", 8)])
def test_container_args_use_cpu_quota_for_xdist(tmp_path: Path, quota: str, workers: int) -> None:
    harness = (
        _supervisor_function("container_args")
        + """
CLASS=cpu INSTANCE=1 GPU="" SLOT=cpu-1 container=test jit_file=test
export PYTEST_XDIST_AUTO_NUM_WORKERS=91
cfg() { jq -r --arg c "$CLASS" "$1" profile.json; }
npm_cache_args() { :; }
pip_cache_args() { :; }
buildkit_args() { :; }
container_args
[[ "$PYTEST_XDIST_AUTO_NUM_WORKERS" == 91 ]]
printf '%s\\n' "${args[@]}"
"""
    )
    profile = {"klassen": {"cpu": {"cpus": json.loads(quota), "speicher_gb": 4, "cpu_shares": 512}}}
    (tmp_path / "profile.json").write_text(json.dumps(profile))
    result = subprocess.run(
        ["bash", "-euc", harness], cwd=tmp_path, timeout=5, capture_output=True, text=True, check=True
    )
    args = result.stdout.splitlines()
    assert args[args.index("--cpus") + 1] == quota
    assert args[args.index("--env") + 1] == f"PYTEST_XDIST_AUTO_NUM_WORKERS={workers}"
