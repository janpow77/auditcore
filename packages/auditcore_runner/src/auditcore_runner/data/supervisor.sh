#!/usr/bin/env bash
# auditcore-runner: hält eine Runner-Instanz bereit (aufgerufen von
# `auditcore-runner supervisor <klasse> <n>`). Je Job ein frischer Container
# mit einer Einmal-Registrierung (JIT). Das GitHub-Token bleibt auf dem Host.
#
# Backend „jit“ holt die Registrierung über die REST-API, Backend „scaleset“
# aus dem Scale-Set der Klasse; dort begrenzt zusätzlich die Nachfrage-Datei des
# Listeners (min(Kapazität, min + zugewiesene Jobs)) die aktiven Instanzen.
#
# Vor jeder Registrierung werden Profil und Soll-Datei neu gelesen: Änderungen
# an Grenzen, Labels oder Soll wirken ab dem nächsten Job, ohne laufende Jobs
# abzubrechen. Überzählige Instanzen registrieren sich nicht mehr (Leerlauf).
# jq-Ausdrücke stehen bewusst in einfachen Anführungszeichen ($c, $g sind jq-Variablen).
# shellcheck disable=SC2016
set -euo pipefail

CLASS="${1:?Klasse fehlt}"
INSTANCE="${2:?Instanznummer fehlt}"
PROFILE="${AUDITCORE_RUNNER_PROFILE:?Profilpfad fehlt}"
POOL_FILE="${AUDITCORE_RUNNER_POOL:-}"
PROGRAM="${AUDITCORE_RUNNER_PROGRAM:-auditcore-runner}"
GPU_CLASS="${AUDITCORE_RUNNER_GPU_CLASS:-}"
GPU_ACCESS="${AUDITCORE_RUNNER_GPU_ACCESS:-cdi}"
BACKEND="${AUDITCORE_RUNNER_BACKEND:-jit}"
DEMAND_FILE="${AUDITCORE_RUNNER_DEMAND:-}"
DEMAND_MAX_AGE="${AUDITCORE_RUNNER_DEMAND_MAX_AGE:-300}"
SLOT="$CLASS-$INSTANCE"
GPU=""
FIREWALL_MARKER="${AUDITCORE_RUNNER_FIREWALL_MARKER:-/run/auditcore-ci-firewall.ok}"
# Installations-Tokens einer GitHub App gelten eine Stunde. Der Überwacher eines
# wartenden Runners lebt beliebig lange; er holt das Token nach dieser Zeit neu.
TOKEN_MAX_AGE="${AUDITCORE_RUNNER_TOKEN_MAX_AGE:-1800}"
TOKEN_AT=0
TOKEN_MAX_AGE_INVALID=""
# Nur ASCII-Ziffern ohne führende Null: Bash rechnet 0600 sonst oktal, 0900 bricht ab.
if ! [[ "$TOKEN_MAX_AGE" =~ ^[123456789][0123456789]{0,3}$ ]] || (( TOKEN_MAX_AGE < 60 || TOKEN_MAX_AGE >= 3600 )); then
  TOKEN_MAX_AGE_INVALID="$TOKEN_MAX_AGE"
  TOKEN_MAX_AGE=1800
fi
SECRET_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/auditcore-runner"
HOST="$(hostname -s)"

runner_id=""
container=""
jit_file=""
current_base=""

log() { printf '%s [%s %s] %s\n' "$(date -Is)" "$CLASS" "$INSTANCE" "$*"; }
if [[ -n "$TOKEN_MAX_AGE_INVALID" ]]; then
  log "AUDITCORE_RUNNER_TOKEN_MAX_AGE=$TOKEN_MAX_AGE_INVALID ungültig (60 bis 3599 s), es gilt 1800"
fi

cfg() { jq -r --arg c "$CLASS" --arg g "$GPU" "$1" "$PROFILE"; }

# Alle Repo-Ziele werden geprüft; die konkrete JIT-Registrierung wird je Slot gewählt.
registration_bases() {
  cfg 'if .ziel.art == "org" then "orgs/" + .ziel.name else ([.ziel.name] + (.ziel.repos_beobachten // []) | unique[] | "repos/" + .) end'
}

registration_base() { "$PROGRAM" ziel "$CLASS" "$SLOT"; }

# Token nur über das Paket (PAT-Datei oder GitHub App); bei „gh“ gilt gh auth.
# Mit „neu“ wird der Zwischenspeicher für App-Tokens umgangen (widerrufenes Token).
load_token() {
  local token
  local -a option=()
  [[ "${1:-}" == neu ]] && option=(--neu)
  if [[ "$(cfg '.auth.art // "gh"')" != "gh" ]]; then
    token="$("$PROGRAM" token "${option[@]}")" || return 1
    [[ -n "$token" ]] || return 1
    GH_TOKEN="$token"
    export GH_TOKEN
  fi
  TOKEN_AT="$(date +%s)"
}

# Token erneuern, wenn es älter als TOKEN_MAX_AGE ist, mit „jetzt“ sofort.
# Scheitert das, bleibt das bisherige Token; der nächste Durchgang versucht es erneut.
refresh_token() {
  local error mode=""
  [[ "${1:-}" == jetzt ]] && mode=neu
  if [[ -n "$mode" ]] || (( $(date +%s) - TOKEN_AT >= TOKEN_MAX_AGE )); then
    error="$(mktemp)"
    load_token "$mode" 2>"$error" \
      || log "Token konnte nicht erneuert werden: $(head -n 1 "$error" 2>/dev/null)"
    rm -f "$error"
  fi
}

# Registrierung löschen: beim Scale-Set über dessen API, sonst über REST.
remove_registration() {
  if [[ "$BACKEND" == "scaleset" ]]; then
    "$PROGRAM" scaleset entfernen "$1" >/dev/null 2>&1
  else
    gh api -X DELETE "$2/actions/runners/$1" >/dev/null 2>&1
  fi
}

cleanup() {
  if [[ -n "$container" ]]; then docker stop --time 20 "$container" >/dev/null 2>&1 || true; fi
  if [[ -n "$runner_id" ]]; then
    refresh_token || true
    remove_registration "$runner_id" "$current_base" || true
  fi
  if [[ -n "$jit_file" ]]; then rm -f "$jit_file"; fi
  if [[ -n "$GPU_CLASS" ]]; then "$PROGRAM" gpu freigeben "$SLOT" >/dev/null 2>&1 || true; fi
}
trap 'cleanup; exit 0' TERM INT

# Darf diese Instanz jetzt einen Job annehmen? Klasse aktiv, Instanz ≤ Maximum,
# Instanz ≤ Soll des Reglers (falls vorhanden), GPU-Karte weiter erlaubt.
allowed() {
  local enabled maximum target
  enabled="$(cfg '.klassen[$c].aktiv // false')"
  maximum="$(cfg '.klassen[$c].max_instanzen // 0')"
  [[ "$enabled" == "true" ]] && (( INSTANCE <= maximum )) || return 1
  if [[ -n "$POOL_FILE" && -r "$POOL_FILE" ]]; then
    target="$(jq -r --arg c "$CLASS" '.klassen[$c].soll // empty' "$POOL_FILE" 2>/dev/null || true)"
    if [[ "$target" =~ ^[0-9]+$ ]] && (( INSTANCE > target )); then return 1; fi
  fi
  demand_allows
}

# Scale-Set: nur so viele Instanzen wie Nachfrage. Eine veraltete oder fehlende
# Datei (Listener aus) begrenzt nicht – Runner bleiben dann nutzbar.
demand_allows() {
  local target written
  [[ -n "$DEMAND_FILE" && -r "$DEMAND_FILE" ]] || return 0
  written="$(jq -r '.zeit_unix // 0' "$DEMAND_FILE" 2>/dev/null || echo 0)"
  [[ "$written" =~ ^[0-9]+$ ]] && (( $(date +%s) - written <= DEMAND_MAX_AGE )) || return 0
  target="$(jq -r --arg c "$CLASS" '.klassen[$c].soll // empty' "$DEMAND_FILE" 2>/dev/null || true)"
  if [[ "$target" =~ ^[0-9]+$ ]] && (( INSTANCE > target )); then return 1; fi
}

# GPU-Klassen: die Karte wird je Job frisch gewählt (frei, VRAM reicht, Nutzer nicht darauf).
choose_gpu() {
  [[ -n "$GPU_CLASS" ]] || return 0
  GPU="$(flock "$SECRET_DIR/gpu.lock" "$PROGRAM" gpu waehlen "$CLASS" --platz "$SLOT" 2>/dev/null)" \
    || { GPU=""; return 1; }
}

wait_until_allowed() {
  local said=0
  install -d -m 0700 "$SECRET_DIR"
  until allowed && choose_gpu; do
    if (( ! said )); then log "Instanz ruht (Klasse aus, über Maximum oder Soll)"; said=1; fi
    # Scale-Set: Nachfrage ändert sich je Job – kürzer warten, damit neue Jobs schnell einen Runner finden.
    if [[ "$BACKEND" == "scaleset" ]]; then sleep 5; else sleep 30; fi
  done
  if (( said )); then log "Instanz wieder frei"; fi
}

wait_for_prerequisites() {
  load_token
  until docker info >/dev/null 2>&1 && all_targets_accessible; do
    log "warte auf Docker und GitHub-Erreichbarkeit"
    sleep 30
    load_token
  done
  if [[ "$(cfg '.netz.aktiv and .netz.sperre_pflicht')" == "true" ]]; then
    until [[ -e "$FIREWALL_MARKER" ]]; do
      log "warte auf die Netzsperre (auditcore-ci-firewall.service)"
      sleep 30
    done
  fi
}

all_targets_accessible() {
  local base
  while IFS= read -r base; do
    [[ -n "$base" ]] && gh api "$base" --silent >/dev/null 2>&1 || return 1
  done <<<"$(registration_bases)"
}

request_jit_config() {
  local name labels
  name="$(cfg '.rechner')-$HOST-$CLASS-$INSTANCE-$(date +%s)"
  if [[ "$BACKEND" == "scaleset" ]]; then
    "$PROGRAM" scaleset jit "$CLASS" "$name"
    return
  fi
  labels="$(cfg '.klassen[$c].labels')"
  jq -n --arg name "$name" --argjson labels "$labels" \
    --argjson group "$(cfg '.ziel.runner_gruppe // 1')" \
    '{name: $name, runner_group_id: $group, labels: $labels, work_folder: "_work"}' \
    | gh api -X POST "$current_base/actions/runners/generate-jitconfig" --input -
}

# Sinkt Soll oder Maximum, während die Registrierung noch auf einen Job wartet,
# wird sie gelöscht und der leere Container beendet. Einen belegten Runner lehnt
# GitHub beim Löschen ab; dann läuft der Job normal zu Ende.
watch_allowed() {
  local id="$1" name="$2" base="$3" docker_pid="$4" desired busy failures=0
  while kill -0 "$docker_pid" 2>/dev/null; do
    sleep 20
    refresh_token
    docker inspect "$name" >/dev/null 2>&1 || continue
    # Nutzer-Vorrang: Karte sofort räumen, auch mitten im Job (der Workflow stößt ihn neu an).
    if [[ -n "$GPU" ]] && ! "$PROGRAM" gpu pruefen "$GPU" >/dev/null 2>&1; then
      log "Nutzer braucht $GPU – Container wird geräumt"
      docker stop --time 20 "$name" >/dev/null 2>&1 || true
      return
    fi
    busy="$(gh api "$base/actions/runners/$id" -q .busy 2>/dev/null || echo unknown)"
    # Drei gescheiterte Abfragen in Folge: Token sofort erneuern (z. B. vorzeitig
    # widerrufen). Ohne gültiges Token blieben Wechsel und Abmeldung aus.
    if [[ "$busy" == unknown ]]; then
      failures=$((failures + 1))
      if (( failures >= 3 )); then
        log "Runner-Status dreimal nicht abrufbar, Anmeldung wird neu geladen"
        refresh_token jetzt
        failures=0
      fi
      continue
    fi
    failures=0
    if [[ "$(cfg '.ziel.art')" == "repo" ]]; then
      desired="$(registration_base 2>/dev/null || true)"
      if [[ "$busy" == "false" && -n "$desired" && "$desired" != "$base" ]] \
        && remove_registration "$id" "$base"; then
        log "freie Registrierung $id wechselt zum nachgefragten Repository"
        docker stop --time 5 "$name" >/dev/null 2>&1 || true
        return
      fi
    fi
    if ! allowed \
      && [[ "$busy" == "false" ]] \
      && remove_registration "$id" "$base"; then
      log "unbenutzte Registrierung $id entfernt"
      docker stop --time 5 "$name" >/dev/null 2>&1 || true
      return
    fi
  done
}

container_args() {
  local network volume shares
  shares="$(cfg '.klassen[$c].cpu_shares')"
  args=(
    --init --rm --name "$container"
    --volume "$jit_file:/run/auditcore/jit:ro"
    --cpus "$(cfg '.klassen[$c].cpus')" --cpu-shares "$shares"
    --memory "$(cfg '.klassen[$c].speicher_gb')g" --pids-limit 4096
    --cap-drop ALL --security-opt no-new-privileges
    --label "auditcore-runner.klasse=$CLASS" --label "auditcore-runner.platz=$SLOT"
    --volume "auditcore-runner-tool-$CLASS-$INSTANCE:/home/runner/_work/_tool"
    --volume "auditcore-runner-cache-$CLASS-$INSTANCE:/home/runner/.cache"
    --volume "auditcore-runner-npm-$CLASS-$INSTANCE:/home/runner/.npm"
    --volume "auditcore-runner-cargo-$CLASS-$INSTANCE:/home/runner/.cargo"
    --env CARGO_HOME=/home/runner/.cargo
  )
  network="$(cfg 'if .netz.aktiv then .netz.name else "" end')"
  if [[ -n "$network" ]]; then args+=(--network "$network"); fi
  volume="$(cfg '.klassen[$c].uv_cache_volume // ""')"
  if [[ -n "$volume" ]]; then
    args+=(--volume "$volume:/home/runner/.cache/uv" --env UV_CACHE_DIR=/home/runner/.cache/uv)
  fi
  if [[ -n "$GPU" ]]; then
    # CDI (Standard): genau diese Karte per UUID; „gpus“ nur für ältere Docker-Versionen.
    if [[ "$GPU_ACCESS" == "cdi" ]]; then
      args+=(--device "nvidia.com/gpu=$GPU")
    else
      args+=(--gpus "\"device=$GPU\"")
    fi
    args+=(--env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True)
    args+=(--label "auditcore-runner.gpu=$GPU")
  fi
}

run_one_job() {
  local response watcher job
  # Eine ruhende Instanz kann lange in wait_until_allowed gewartet haben.
  refresh_token
  # Das Repo-Ziel muss auch nach der Command Substitution für Überwachung und Abmeldung gelten.
  current_base="$(registration_base)" || return 1
  [[ -n "$current_base" ]] || return 1
  response="$(request_jit_config)" || return 1
  runner_id="$(jq -r '.runner.id' <<<"$response")"
  container="auditcore-runner-$CLASS-$INSTANCE-$runner_id"
  install -d -m 0700 "$SECRET_DIR"
  jit_file="$SECRET_DIR/jit-$CLASS-$INSTANCE"
  # Die JIT-Konfiguration liegt als Datei auf tmpfs (Verzeichnis 0700) und wird
  # eingebunden – nicht als Umgebungsvariable, damit sie nicht in `docker inspect` steht.
  (umask 022; jq -r '.encoded_jit_config' <<<"$response" >"$jit_file")
  container_args
  log "Runner $runner_id registriert, starte Container"
  docker run "${args[@]}" "$(cfg '.image')" &
  job=$!
  watch_allowed "$runner_id" "$container" "$current_base" "$job" &
  watcher=$!
  wait "$job" || log "Container endete mit Fehler"
  kill "$watcher" 2>/dev/null || true
  container=""
  rm -f "$jit_file"
  jit_file=""
  refresh_token
  remove_registration "$runner_id" "$current_base" || true
  runner_id=""
  current_base=""
  if [[ -n "$GPU" ]]; then "$PROGRAM" gpu freigeben "$SLOT" >/dev/null 2>&1 || true; fi
  GPU=""
}

while true; do
  wait_for_prerequisites
  wait_until_allowed
  if ! run_one_job; then
    cleanup
    GPU=""
    log "Registrierung fehlgeschlagen, neuer Versuch in 60 s"
    sleep 60
  fi
  sleep 2
done
