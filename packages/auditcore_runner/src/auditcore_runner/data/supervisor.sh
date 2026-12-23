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
if ! [[ "$TOKEN_MAX_AGE" =~ ^[0-9]+$ ]] || (( TOKEN_MAX_AGE < 60 || TOKEN_MAX_AGE >= 3600 )); then
  TOKEN_MAX_AGE_INVALID="$TOKEN_MAX_AGE"
  TOKEN_MAX_AGE=1800
fi
SECRET_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/auditcore-runner"
# Der Webhook-Empfänger schreibt bei jedem neuen passenden Job in diese Datei;
# ein wartender Runner prüft sie alle 2 s und wechselt dann sofort das Repository.
TRIGGER_FILE="${AUDITCORE_RUNNER_TRIGGER:-${XDG_STATE_HOME:-${HOME:-}/.local/state}/auditcore-runner/webhook/ausloeser}"
HOST="$(hostname -s)"

# Ob ein Auftrag läuft, zeigt der Container selbst. GitHub wird bei freiem Runner nur
# so oft gefragt, um eine verschwundene Registrierung zu bemerken.
REGISTRATION_CHECK=900
# Größter Abstand der Abfragen, wenn GitHub nicht antwortet oder das Löschen scheitert.
ASK_DELAY_MAX=300
# So lange darf ein Container ohne Registrierung weder Listener noch Worker zeigen.
SILENT_MAX=300

runner_id=""
runner_name=""
container=""
jit_file=""
current_base=""

log() { printf '%s [%s %s] %s\n' "$(date -Is)" "$CLASS" "$INSTANCE" "$*"; }
if [[ -n "$TOKEN_MAX_AGE_INVALID" ]]; then
  log "AUDITCORE_RUNNER_TOKEN_MAX_AGE=$TOKEN_MAX_AGE_INVALID ungültig (60 bis 3599 s), es gilt 1800"
fi

# Eine laufende Schleife behält ihren alten Text. Nach einem Update endet sie zwischen
# zwei Aufträgen; systemd (Restart=always) startet die neue Fassung. Fehlt die Datei oder
# das Programm während der Installation, läuft sie weiter und prüft beim nächsten Mal.
script_sum() { { cksum <"${BASH_SOURCE[0]:-}"; } 2>/dev/null || true; }
SCRIPT_SUM="$(script_sum)"
renew_if_updated() {
  local current
  current="$(script_sum)"
  if [[ -n "$current" && -n "$SCRIPT_SUM" && "$current" != "$SCRIPT_SUM" ]] && command -v "$PROGRAM" >/dev/null 2>&1; then
    log "neue Fassung installiert, Neustart"
    exit 0
  fi
}

cfg() { jq -r --arg c "$CLASS" --arg g "$GPU" "$1" "$PROFILE"; }

# Die vollständige Abfrage aller Ziele übernimmt der Statusdienst.
registration_bases() {
  cfg 'if .ziel.art == "org" then "orgs/" + .ziel.name else ([.ziel.name] + (.ziel.repos_beobachten // []) | unique[] | "repos/" + .) end'
}

# Mit Argument (bisherige Basis) bleibt eine freie Registrierung ohne Nachfrage, wo sie ist.
registration_base() { "$PROGRAM" ziel "$CLASS" "$SLOT" ${1:+--aktuell "$1"}; }
# Belegt oder abgemeldet: der eigene Platz deckt keine Nachfrage mehr (nur Repo-Pool).
release_placement() {
  [[ "$(cfg '.ziel.art')" == "repo" ]] || return 0
  "$PROGRAM" ziel "$CLASS" "$SLOT" --belegt >/dev/null 2>&1 || true
}

# Token nur über das Paket (PAT-Datei oder GitHub App); bei „gh“ gilt gh auth.
load_token() {
  local token
  if [[ "$(cfg '.auth.art // "gh"')" != "gh" ]]; then
    token="$("$PROGRAM" token)" || return 1
    [[ -n "$token" ]] || return 1
    GH_TOKEN="$token"
    export GH_TOKEN
  fi
  TOKEN_AT="$(date +%s)"
}

# Token erneuern, wenn es älter als TOKEN_MAX_AGE ist, mit „jetzt“ sofort.
# Scheitert das, bleibt das bisherige Token; der nächste Durchgang versucht es erneut.
refresh_token() {
  local error
  if [[ "${1:-}" == jetzt ]] || (( $(date +%s) - TOKEN_AT >= TOKEN_MAX_AGE )); then
    error="$(mktemp)"
    load_token 2>"$error" \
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
    renew_if_updated
    if (( ! said )); then log "Instanz ruht (Klasse aus, über Maximum oder Soll)"; said=1; fi
    # Scale-Set: Nachfrage ändert sich je Job – kürzer warten, damit neue Jobs schnell einen Runner finden.
    if [[ "$BACKEND" == "scaleset" ]]; then sleep 5; else sleep 30; fi
  done
  if (( said )); then log "Instanz wieder frei"; fi
}

wait_for_prerequisites() {
  load_token
  until docker info >/dev/null 2>&1; do
    log "warte auf Docker"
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

target_accessible() {
  local base
  while IFS= read -r base; do
    if [[ -n "$base" && "$base" == "$current_base" ]]; then
      gh api "$base" --silent >/dev/null 2>&1 || return 1
      return 0
    fi
  done <<<"$(registration_bases)"
  return 1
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

# Ein hängender Docker-Dienst darf die Überwachung nicht festhalten.
docker_quick() { timeout -k 2 10 docker "$@"; }

# Läuft im Container ein Auftrag? „none“: Docker antwortet, zeigt aber weder Listener
# noch Worker (Start oder abgestürzter Listener). „unknown“: Docker antwortet nicht.
local_busy() {
  local processes
  if ! processes="$(docker_quick top "$1" -eo pid,comm 2>/dev/null)"; then echo unknown
  elif [[ "$processes" == *Runner.Worker* ]]; then echo true
  elif [[ "$processes" == *Runner.Listener* ]]; then echo false
  else echo none; fi
}

# Dasselbe aus Sicht von GitHub; „gone“, wenn die Registrierung fehlt. Ein 404 zählt
# nur, wenn die Runner-Liste lesbar ist, sonst fehlt der Anmeldung das Recht.
github_busy() {
  local answer
  if answer="$(gh api "$1/actions/runners/$2" -q .busy 2>&1)"; then
    if [[ "$answer" == true || "$answer" == false ]]; then echo "$answer"; else echo unknown; fi
  elif [[ "$answer" == *"HTTP 404"* ]] && gh api "$1/actions/runners?per_page=1" --silent >/dev/null 2>&1; then
    echo gone
  else
    echo unknown
  fi
}

# Die folgenden Funktionen arbeiten auf den lokalen Variablen von watch_allowed.

# Abfragen ohne Fortschritt strecken: 20 s, 40 s, … bis ASK_DELAY_MAX.
postpone() {
  delay=$(( delay ? delay * 2 : 20 ))
  if (( delay > ASK_DELAY_MAX )); then delay="$ASK_DELAY_MAX"; fi
  next_ask=$(( $(date +%s) + delay ))
}

# Setzt busy; scheitert ohne Antwort.
ask_github() {
  busy="$(github_busy "$base" "$id")"
  if [[ "$busy" != unknown ]]; then
    failures=0
    checked="$(date +%s)"
    return 0
  fi
  postpone
  # Drei gescheiterte Abfragen in Folge: Token sofort erneuern (z. B. vorzeitig
  # widerrufen). Ohne gültiges Token blieben Wechsel und Abmeldung aus.
  failures=$((failures + 1))
  if (( failures >= 3 )); then
    log "Runner-Status dreimal nicht abrufbar, Anmeldung wird neu geladen"
    refresh_token jetzt
    failures=0
  fi
  return 1
}

# Die Registrierung fehlt bei GitHub. Eine einzelne Antwort kann falsch sein; gestoppt
# wird erst nach der zweiten, mindestens 20 s später und unmittelbar vor dem Stopp.
# Erfolg: jetzt stoppen.
confirm_gone() {
  if (( ! gone )); then
    gone=1
    next_ask=$(( $(date +%s) + 21 ))
    log "Registrierung $id bei GitHub nicht gefunden, zweite Abfrage folgt"
    release_placement
    released=1
    return 1
  fi
  if (( silent && $(date +%s) - silent < SILENT_MAX )); then
    next_ask=$((silent + SILENT_MAX))
    return 1
  fi
  if ! may_stop; then postpone; return 1; fi
  log "Registrierung $id besteht bei GitHub nicht mehr"
}

# Ohne Registrierung darf der Container enden, wenn der Listener ohne Auftrag wartet
# oder Docker seit SILENT_MAX weder Listener noch Worker zeigt.
may_stop() {
  case "$(local_busy "$name")" in
    false) return 0 ;;
    none)
      (( silent && $(date +%s) - silent >= SILENT_MAX )) || return 1
      log "seit $((SILENT_MAX / 60)) Minuten weder Runner.Listener noch Runner.Worker in $name, Container wird beendet"
      ;;
    *) return 1 ;;
  esac
}

# Meldet, ob der Nutzer die Karte braucht. Nur der eigene Exit-Code 10 räumt: Während
# einer Installation fehlt das Programm kurz, das darf keinen Auftrag abbrechen.
gpu_needed() {
  local code=0
  "$PROGRAM" gpu pruefen "$GPU" >/dev/null 2>&1 || code=$?
  if (( code != 0 && code != 10 )); then
    if (( ! gpu_failed )); then log "GPU-Prüfung gescheitert (Exit $code), Container läuft weiter"; fi
    gpu_failed=1
  else
    gpu_failed=0
  fi
  (( code == 10 ))
}

# Umzug oder Abmeldung eines freien Runners. Erfolg: jetzt stoppen.
remove_free_registration() {
  if ask_github; then
    if [[ "$busy" == gone ]]; then confirm_gone; return; fi
    if [[ "$busy" == false ]] && remove_registration "$id" "$base"; then
      log "$reason"
      removed=1
      # Nur nach geglücktem Wechsel stimmt der eben gemeldete Platz.
      if (( ! switching )); then release_placement; fi
      # Ein eben noch zugeteilter Auftrag zeigt sich erst mit dem Start von Runner.Worker.
      sleep 5
      may_stop
      return
    fi
    postpone
  fi
  release_placement
  released=1
  return 1
}

# Sinkt Soll oder Maximum, während die Registrierung noch auf einen Job wartet,
# wird sie gelöscht und der leere Container beendet. Einen belegten Runner lehnt
# GitHub beim Löschen ab; dann läuft der Job normal zu Ende. Zwischen Zuteilung und
# Start von Runner.Worker sieht der Container frei aus: Vor dem Löschen wird deshalb
# GitHub gefragt, und gestoppt wird nur, wenn danach sicher kein Auftrag läuft.
watch_allowed() {
  local id="$1" name="$2" base="$3" docker_pid="$4" desired busy state waited seen stamp now checked reason
  local failures=0 released=0 removed=0 switching=0 gone=0 silent=0 delay=0 next_ask=0 gpu_failed=0
  checked="$(date +%s)"
  seen="$(cat "${TRIGGER_FILE:-}" 2>/dev/null || true)"
  while kill -0 "$docker_pid" 2>/dev/null; do
    # Höchstens 20 s warten, bei einer Webhook-Meldung (Dateiinhalt neu) sofort prüfen.
    waited=0
    while (( waited < 20 )); do
      sleep 2
      waited=$((waited + 2))
      stamp="$(cat "${TRIGGER_FILE:-}" 2>/dev/null || true)"
      if [[ "$stamp" != "$seen" ]]; then seen="$stamp"; break; fi
    done
    refresh_token
    docker_quick inspect "$name" >/dev/null 2>&1 || continue
    # Nutzer-Vorrang: Karte sofort räumen, auch mitten im Job (der Workflow stößt ihn neu an).
    if [[ -n "$GPU" ]] && gpu_needed; then
      log "Nutzer braucht $GPU – Container wird geräumt"
      docker stop --time 20 "$name" >/dev/null 2>&1 || true
      return
    fi
    state="$(local_busy "$name")"
    now="$(date +%s)"
    if [[ "$state" != none ]]; then silent=0; elif (( ! silent )); then silent="$now"; fi
    if (( removed )); then
      if may_stop; then break; fi
      continue
    fi
    if [[ "$state" == true ]]; then
      if (( ! released )); then release_placement; released=1; fi
      gone=0 delay=0 next_ask=0
      continue
    fi
    (( now >= next_ask )) || continue
    if [[ "$state" != false ]] || (( gone || now - checked >= REGISTRATION_CHECK )); then
      ask_github || continue
      if [[ "$busy" == gone ]]; then
        if confirm_gone; then break; fi
        continue
      fi
      gone=0
      if [[ "$state" == false && "$busy" == false ]]; then delay=0; else postpone; fi
      if [[ "$busy" == true ]]; then
        if (( ! released )); then release_placement; released=1; fi
        continue
      fi
    fi
    # Nur freie Registrierungen fragen nach dem Ziel (sie melden dabei ihren Platz).
    reason="" switching=0
    if [[ "$(cfg '.ziel.art')" == "repo" ]]; then
      released=0
      desired="$(registration_base "$base" 2>/dev/null || true)"
      if [[ -n "$desired" && "$desired" != "$base" ]]; then
        reason="freie Registrierung $id wechselt zum nachgefragten Repository"
        switching=1
      fi
    fi
    if [[ -z "$reason" ]] && ! allowed; then reason="unbenutzte Registrierung $id entfernt"; fi
    [[ -n "$reason" ]] || continue
    if remove_free_registration; then break; fi
  done
  kill -0 "$docker_pid" 2>/dev/null || return 0
  docker stop --time 5 "$name" >/dev/null 2>&1 || true
}

pip_cache_args() {
  entry_args=()
  [[ "$BACKEND" == jit && "$current_base" == repos/* ]] || return 0
  [[ "$(cfg '.klassen[$c].pip_lan_cache == true')" == true ]] || return 0
  local run="$HOME/.local/share/flow-agent/pypi/run" relay
  relay="$(dirname "${BASH_SOURCE[0]}")/../pip_relay.py"
  if [[ ! -S "$run/proxy.sock" || ! -r "$relay" ]]; then
    log "FlowAgent-Paketserver oder Relay fehlt, verwende den pip-Standard"
    return 0
  fi
  args+=(--mount "type=bind,src=$run,dst=/run/auditcore/pypi,readonly"
    --mount "type=bind,src=$relay,dst=/run/auditcore/pip_relay.py,readonly"
    --entrypoint /usr/bin/python3)
  entry_args=(-I -B /run/auditcore/pip_relay.py)
}

# Gemeinsamer npm-Vorrat aller Plätze: nur `_cacache` (npm schreibt dort ohne Sperren und
# prüft die Inhalte). `_npx` und `_prebuilds` enthalten ausführbare Dateien ohne diese
# Prüfung und bleiben je Platz. Docker legt neue Volumes und Einhängepunkte als root an;
# deshalb stellt ein Hilfscontainer die Rechte beider Seiten vor jedem Auftrag her. So
# bleibt auch der eigene Vorrat des Platzes beschreibbar, auf den ein Auftrag ausweicht.
# Eine Verknüpfung als Einhängepunkt lehnt er ab: Docker folgte ihr, und der gemeinsame
# Vorrat läge dann über einem Systemordner des Containers.
npm_cache_args() {
  local volume
  volume="$(cfg '.klassen[$c].npm_cache_volume // ""')"
  [[ -n "$volume" ]] || return 0
  if timeout -k 5 30 docker run --rm --user 0 --network none --security-opt no-new-privileges \
    --cap-drop ALL --cap-add CHOWN --cap-add DAC_OVERRIDE --cap-add FOWNER \
    --volume "auditcore-runner-npm-$CLASS-$INSTANCE:/home/runner/.npm" --volume "$volume:/vorrat:nocopy" \
    --entrypoint /bin/sh "$(cfg '.image')" \
    -c '[ ! -L "$1" ] && mkdir -p "$1" && chown -h runner:runner "$1" /vorrat && chmod 755 "$1" /vorrat' _ /home/runner/.npm/_cacache >/dev/null 2>&1; then
    args+=(--volume "$volume:/home/runner/.npm/_cacache")
  else
    log "gemeinsamer npm-Vorrat $volume nicht verfügbar, verwende den eigenen"
  fi
}

container_args() {
  local network volume shares cpus workers
  cpus="$(cfg '.klassen[$c].cpus')"
  workers="$(jq -nr --argjson quota "$cpus" '[1, ($quota | floor)] | max')"
  shares="$(cfg '.klassen[$c].cpu_shares')"
  args=(
    --init --rm --name "$container"
    --volume "$jit_file:/run/auditcore/jit:ro"
    --cpus "$cpus" --cpu-shares "$shares"
    --env "PYTEST_XDIST_AUTO_NUM_WORKERS=$workers"
    --memory "$(cfg '.klassen[$c].speicher_gb')g" --pids-limit 4096
    --cap-drop ALL --security-opt no-new-privileges
    --label "auditcore-runner.klasse=$CLASS" --label "auditcore-runner.platz=$SLOT"
    --volume "auditcore-runner-tool-$CLASS-$INSTANCE:/home/runner/_work/_tool"
    --volume "auditcore-runner-cache-$CLASS-$INSTANCE:/home/runner/.cache"
    --volume "auditcore-runner-npm-$CLASS-$INSTANCE:/home/runner/.npm"
    --volume "auditcore-runner-cargo-$CLASS-$INSTANCE:/home/runner/.cargo"
    --env CARGO_HOME=/home/runner/.cargo
  )
  if [[ -n "${runner_name:-}" ]]; then args+=(--label "auditcore-runner.name=$runner_name"); fi
  network="$(cfg 'if .netz.aktiv then .netz.name else "" end')"
  if [[ -n "$network" ]]; then args+=(--network "$network"); fi
  volume="$(cfg '.klassen[$c].uv_cache_volume // ""')"
  if [[ -n "$volume" ]]; then
    args+=(--volume "$volume:/home/runner/.cache/uv" --env UV_CACHE_DIR=/home/runner/.cache/uv)
  fi
  npm_cache_args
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
  pip_cache_args
  buildkit_args
}

# BuildKit-Zugang (Klassen mit dem Label aus buildkit.label): Client-Zertifikate
# read-only und Endpunkt als Umgebung. Fehlen Zertifikate, läuft der Job ohne.
buildkit_args() {
  local line extra error
  [[ "$(cfg '.buildkit.aktiv // false')" == "true" ]] || return 0
  error="$(mktemp)"
  if ! extra="$("$PROGRAM" buildkit runner-argumente "$CLASS" 2>"$error")"; then
    log "ohne BuildKit-Zugang: $(head -n 1 "$error" 2>/dev/null)"
    rm -f "$error"
    return 0
  fi
  rm -f "$error"
  while IFS= read -r line; do
    if [[ -n "$line" ]]; then args+=("$line"); fi
  done <<<"$extra"
}

run_one_job() {
  local response watcher job
  # Eine ruhende Instanz kann lange in wait_until_allowed gewartet haben.
  refresh_token
  # Das Repo-Ziel muss auch nach der Command Substitution für Überwachung und Abmeldung gelten.
  current_base="$(registration_base)" || return $?
  [[ -n "$current_base" ]] || return 1
  refresh_token
  if ! target_accessible; then
    log "Registrierungsziel fehlt im Profil oder ist nicht erreichbar"
    return 1
  fi
  response="$(request_jit_config)" || return 1
  runner_id="$(jq -r '.runner.id' <<<"$response")"
  runner_name="$(jq -r '.runner.name // empty' <<<"$response")"
  container="auditcore-runner-$CLASS-$INSTANCE-$runner_id"
  install -d -m 0700 "$SECRET_DIR"
  jit_file="$SECRET_DIR/jit-$CLASS-$INSTANCE"
  # Die JIT-Konfiguration liegt als Datei auf tmpfs (Verzeichnis 0700) und wird
  # eingebunden – nicht als Umgebungsvariable, damit sie nicht in `docker inspect` steht.
  (umask 022; jq -r '.encoded_jit_config' <<<"$response" >"$jit_file")
  container_args
  log "Runner $runner_id registriert, starte Container"
  docker run "${args[@]}" "$(cfg '.image')" "${entry_args[@]}" &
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
  renew_if_updated
  wait_for_prerequisites
  wait_until_allowed
  if run_one_job; then
    sleep 2
  else
    result=$?
    cleanup
    GPU=""
    if [[ "$result" == 75 ]]; then
      log "Warteschlangenabgleich läuft, neue Zielauswahl in 5 s"
      sleep 5
      continue
    fi
    log "Registrierung fehlgeschlagen, neuer Versuch in 60 s"
    sleep 60
  fi
done
