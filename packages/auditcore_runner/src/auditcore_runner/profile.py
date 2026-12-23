"""Runner profile of one machine: classes, limits, target source and scaling rules.

The model is independent of any repository or host; defaults are generic and
the example profiles (``data/profiles``) carry concrete machines.
"""

from __future__ import annotations

import ipaddress
import os
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

# Class names are free (RUN-011); these are only the names of the standard template.
TEMPLATE_CLASSES = ("cpu", "cpu-gross", "gpu-16gb", "gpu-8gb")
TEMPLATE_GPU_CLASSES = ("gpu-16gb", "gpu-8gb")
CLASS_KINDS = ("cpu", "gpu")
# Used in unit, container, volume and scale set names – keep it short and plain.
CLASS_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}$")
BASE_LABELS = ("self-hosted", "linux", "x64")
TARGET_SOURCES = ("statisch", "lokal", "datei")
SCOPES = ("repo", "org")
AUTH_KINDS = ("gh", "pat", "app")
DEFAULT_IMAGE = "auditcore-runner:local"
BACKENDS = ("jit", "scaleset")
GPU_ACCESS = ("cdi", "gpus")
EGRESS_MODES = ("aus", "allowlist")
# Hosts a CI job typically needs (GitHub, PyPI, npm, container registries); GitHub's
# own ranges come from api.github.com/meta (``egress_github_meta``).
DEFAULT_EGRESS_HOSTS = (
    "github.com",
    "api.github.com",
    "codeload.github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
    "pypi.org",
    "files.pythonhosted.org",
    "registry.npmjs.org",
    "ghcr.io",
    "pkg-containers.githubusercontent.com",
    "registry-1.docker.io",
    "auth.docker.io",
    "production.cloudflare.docker.com",
)
DEFAULT_GITHUB_META = ("api", "web", "git", "packages", "actions")
UV_CACHE_VOLUME = "auditcore-runner-uv"
# BuildKit-Dienst (Docker-Builds ohne Docker-Socket im Runner): rootless, Version gepinnt.
BUILDKIT_VERSION = "0.35.1"
# Digests der rootless-Abbilder bekannter Versionen; andere Versionen laufen ohne Digest-Pin.
BUILDKIT_DIGESTS = {"0.35.1": "sha256:7d02292556e66feea6d2d89b7ec143503b57e4f59a4efc6b7ece8547e4d3e5be"}
BUILDKIT_LABEL = "docker-build"
# Was Dockerfiles typischerweise laden: Registries, Paketquellen von Python, Node, Debian, Rust, GitHub.
DEFAULT_BUILDKIT_EGRESS_HOSTS = (
    "ghcr.io",
    "pkg-containers.githubusercontent.com",
    "registry-1.docker.io",
    "auth.docker.io",
    "production.cloudflare.docker.com",
    "pypi.org",
    "files.pythonhosted.org",
    "registry.npmjs.org",
    "deb.debian.org",
    "security.debian.org",
    "static.rust-lang.org",
    "crates.io",
    "index.crates.io",
    "static.crates.io",
    "github.com",
    "codeload.github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
)


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "auditcore-runner"


def state_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "auditcore-runner"


def default_profile_path() -> Path:
    """``AUDITCORE_RUNNER_PROFILE`` (set by the units) or the profile in the config directory."""
    configured = os.environ.get("AUDITCORE_RUNNER_PROFILE")
    return Path(configured) if configured else config_dir() / "profil.json"


def expand(path: str) -> Path:
    return Path(os.path.expanduser(path))


@dataclass(frozen=True)
class Target:
    """Where runners register: one/multiple repositories or a whole organisation."""

    scope: str = "repo"
    name: str = ""
    runner_group_id: int = 1
    watched_repos: tuple[str, ...] = ()
    known_runner_prefixes: tuple[str, ...] = ()

    @property
    def api_base(self) -> str:
        return f"repos/{self.name}" if self.scope == "repo" else f"orgs/{self.name}"

    @property
    def queue_repos(self) -> tuple[str, ...]:
        return self.registration_repos if self.scope == "repo" else self.watched_repos

    @property
    def registration_repos(self) -> tuple[str, ...]:
        """Repositories that can receive a JIT runner; org runners use one org registration."""
        if self.scope != "repo":
            return ()
        return tuple(dict.fromkeys((self.name, *self.watched_repos)))

    @property
    def registration_bases(self) -> tuple[str, ...]:
        """API bases containing runners owned by this profile."""
        if self.scope == "org":
            return (self.api_base,)
        return tuple(f"repos/{repo}" for repo in self.registration_repos)


@dataclass(frozen=True)
class Auth:
    """Credentials are only ever referenced by file path, never stored."""

    kind: str = "gh"
    token_file: str = ""
    app_id: int = 0
    app_key_file: str = ""
    installation_id: int = 0


@dataclass(frozen=True)
class RunnerClass:
    enabled: bool
    cpus: int
    memory_gb: int
    max_instances: int
    labels: tuple[str, ...]
    cpu_shares: int = 512
    nice: int = 10
    io_weight: int = 100
    uv_cache_volume: str = UV_CACHE_VOLUME
    quiet_max: int = -1
    min_instances: int = 0
    vram_mb: int = 0
    kind: str = "cpu"
    pip_lan_cache: bool = False
    npm_cache_volume: str = ""

    @property
    def is_gpu(self) -> bool:
        return self.kind == "gpu"

    def cap_quiet(self) -> int:
        """Instances allowed while the thermal source reports quiet mode."""
        return self.max_instances if self.quiet_max < 0 else min(self.quiet_max, self.max_instances)


@dataclass(frozen=True)
class GpuPolicy:
    uuid: str
    name: str
    vram_mb: int
    allowed: bool
    runner_class: str
    index: int = 0


@dataclass(frozen=True)
class Network:
    name: str = "auditcore-ci"
    subnet: str = "172.30.250.0/24"
    bridge: str = "br-auditcore-ci"
    mtu: int = 0  # 0: Docker-Standard (1500)
    enabled: bool = True
    firewall_required: bool = True
    egress: str = "aus"
    egress_hosts: tuple[str, ...] = DEFAULT_EGRESS_HOSTS
    egress_github_meta: tuple[str, ...] = DEFAULT_GITHUB_META
    egress_ports: tuple[int, ...] = (80, 443)


@dataclass(frozen=True)
class BuildKit:
    """Gemeinsamer BuildKit-Dienst im Runner-Netz; Klassen mit ``label`` bekommen Zugang (mTLS).

    ``address`` leer: letzte Host-Adresse des Runner-Subnetzes (feste IP für die Netzsperre).
    ``uid``/``subuid``: eigene, auf dem Host unbenutzte Kennung für buildkitd und
    deren Bereich untergeordneter Kennungen (65536) für die Build-Schritte; nicht
    die UID 1000 des Abbilds, die auf vielen Hosts dem Docker-berechtigten Nutzer gehört.
    """

    enabled: bool = False
    version: str = BUILDKIT_VERSION
    image: str = ""
    name: str = "auditcore-buildkit"
    address: str = ""
    port: int = 1234
    cache_gb: int = 60
    cpus: int = 4
    memory_gb: int = 8
    label: str = BUILDKIT_LABEL
    apparmor: str = "rootlesskit"
    uid: int = 61000
    subuid: int = 400000
    egress_hosts: tuple[str, ...] = DEFAULT_BUILDKIT_EGRESS_HOSTS

    def image_ref(self) -> str:
        if self.image:
            return self.image
        digest = BUILDKIT_DIGESTS.get(self.version)
        base = f"moby/buildkit:v{self.version}-rootless"
        return f"{base}@{digest}" if digest else base

    @property
    def endpoint(self) -> str:
        return f"tcp://{self.name}:{self.port}"


@dataclass(frozen=True)
class ScaleSetSettings:
    """Backend ``scaleset``: one scale set per class, named ``<praefix>-<klasse>``."""

    name_prefix: str = ""
    runner_group: str = "default"


@dataclass(frozen=True)
class ThermalSource:
    """Optional HTTP-JSON source of throttling/temperature data (off by default).

    Field paths use dots and ``[*]`` for lists, e.g. ``gpus[*].temp``; several
    temperature paths are combined by maximum, several limits by minimum.
    """

    enabled: bool = False
    url: str = ""
    throttling_paths: tuple[str, ...] = ()
    temperature_paths: tuple[str, ...] = ()
    limit_paths: tuple[str, ...] = ()
    mode_path: str = ""
    quiet_value: str = ""
    margin_c: float = 3.0


@dataclass(frozen=True)
class Scaling:
    """Thresholds of the built-in autoscaler (target source ``lokal``); neutral defaults."""

    interactive_priority: bool = False
    idle_minutes: int = 10
    share_while_active: float = 0.25
    interactive_cards: tuple[int, ...] = ()
    interactive_card_idle_minutes: int = 15
    swap_lock_gb: float = 0.0
    swap_in_max_per_s: float = 256.0
    min_free_memory_gb: float = 4.0
    load_per_core_max: float = 0.8
    temperature_max_c: float = 85.0
    full_power_from_hour: int = 0
    full_power_to_hour: int = 0
    spare_idle_runners: int = 1
    hold_seconds: int = 300
    interval_seconds: int = 30
    thermal: ThermalSource = field(default_factory=ThermalSource)
    gpu_shared_services: tuple[str, ...] = ()


@dataclass(frozen=True)
class Priority:
    """Rank of a runner class or check profile (1 = highest); same fields as the central regulator."""

    name: str
    rank: int
    preemptible: bool = True
    minimum: int = 0


@dataclass(frozen=True)
class TargetSource:
    kind: str = "statisch"
    file: str = "~/.config/auditcore-runner/soll.json"


@dataclass(frozen=True)
class Change:
    """Who changed the profile last (shown locally and centrally)."""

    time: str = ""
    source: str = "lokal"
    who: str = ""


SYNC_MODES = ("aus", "flow-agent")
CHANGE_SOURCES = ("lokal", "flow-agent")


@dataclass(frozen=True)
class Profile:
    host: str
    target: Target = field(default_factory=Target)
    auth: Auth = field(default_factory=Auth)
    image: str = DEFAULT_IMAGE
    backend: str = "jit"
    scale_set: ScaleSetSettings = field(default_factory=ScaleSetSettings)
    gpu_access: str = "cdi"
    reserve_cpus: int = 4
    reserve_memory_gb: int = 12
    network: Network = field(default_factory=Network)
    buildkit: BuildKit = field(default_factory=BuildKit)
    source: TargetSource = field(default_factory=TargetSource)
    scaling: Scaling = field(default_factory=Scaling)
    classes: dict[str, RunnerClass] = field(default_factory=dict)
    gpus: tuple[GpuPolicy, ...] = ()
    priorities: tuple[Priority, ...] = ()
    version: int = 0
    change: Change = field(default_factory=Change)
    sync: str = "aus"
    delete_orphans: bool = False

    def gpu_classes(self) -> list[str]:
        return sorted(name for name, settings in self.classes.items() if settings.is_gpu)

    def gpus_of(self, runner_class: str) -> list[GpuPolicy]:
        """Cards a GPU class may use; which one is picked is decided per job at start."""
        return [g for g in self.gpus if g.allowed and g.runner_class == runner_class]

    def runner_prefix(self) -> str:
        """Names of runners registered by this machine start with this prefix."""
        return f"{self.host}-"

    def scale_set_name(self, runner_class: str) -> str:
        """Scale set of a class; workflows select it with ``runs-on: <name>``."""
        return f"{self.scale_set.name_prefix or self.host}-{runner_class}"

    def known_prefixes(self) -> tuple[str, ...]:
        return (self.runner_prefix(), *self.target.known_runner_prefixes)

    def priority_of(self, name: str) -> Priority | None:
        return next((p for p in self.priorities if p.name == name), None)

    def buildkit_classes(self) -> list[str]:
        """Klassen, deren Container den BuildKit-Dienst erreichen dürfen (Label ``buildkit.label``)."""
        if not self.buildkit.enabled:
            return []
        return sorted(name for name, c in self.classes.items() if self.buildkit.label in c.labels)

    def buildkit_address(self) -> str:
        """Feste IPv4-Adresse des BuildKit-Dienstes im Runner-Netz."""
        if self.buildkit.address:
            return self.buildkit.address
        try:
            subnet = ipaddress.ip_network(self.network.subnet)
        except ValueError:
            return ""
        return str(subnet.broadcast_address - 1)

    def dynamic_range(self) -> str:
        """Bereich, aus dem Docker Runner-Adressen vergibt: untere Hälfte des Subnetzes.

        Nur mit BuildKit-Dienst; dessen feste Adresse liegt außerhalb, damit kein
        Runner sie vorher belegt. Leer: Docker vergibt aus dem ganzen Subnetz.
        """
        if not self.buildkit.enabled:
            return ""
        try:
            subnet = ipaddress.ip_network(self.network.subnet)
        except ValueError:
            return ""
        if subnet.prefixlen >= subnet.max_prefixlen:
            return ""
        return str(next(subnet.subnets(prefixlen_diff=1)))

    def pool_path(self) -> Path | None:
        """Pool file the supervisors obey, or None for static targets."""
        if self.source.kind == "statisch":
            return None
        if self.source.kind == "lokal":
            return state_dir() / "soll.json"
        return expand(self.source.file)


def with_class(profile: Profile, name: str, runner_class: RunnerClass) -> Profile:
    return replace(profile, classes={**profile.classes, name: runner_class})
