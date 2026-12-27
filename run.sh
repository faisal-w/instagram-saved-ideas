#!/usr/bin/env bash
# Run the whole pipeline from scratch: setup -> Chrome -> login -> export -> database -> (vision) -> dashboard.
#
#   ./run.sh                 full run (vision step skipped unless results already exist)
#   ./run.sh --vision        also download media + build contact sheets for uncaptioned posts
#   ./run.sh --from db       start at a step: setup | chrome | export | db | vision | merge | dashboard
#   ./run.sh --only export   run a single step
#
# Env overrides: IG_DATA_DIR (default ./data), CDP_PORT (9222), CHROME (path to chrome),
#                CHROME_PROFILE (debug profile dir), PYTHON (python with deps), NO_OPEN=1 (don't open dashboard)
set -euo pipefail

cd "$(dirname "$0")"
ROOT="$(pwd)"
IG_DATA_DIR="${IG_DATA_DIR:-$ROOT/data}"
IG_DATA_DIR="${IG_DATA_DIR//\\//}"   # Windows backslashes break bash globs
export IG_DATA_DIR
CDP_PORT="${CDP_PORT:-9222}"
export CDP_URL="http://127.0.0.1:$CDP_PORT"
STEPS=(setup chrome export db vision merge dashboard)
FROM=setup; ONLY=""; WANT_VISION=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --vision) WANT_VISION=1 ;;
    --from) FROM="$2"; shift ;;
    --only) ONLY="$2"; shift ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

c_blue=$'\e[1;34m'; c_yel=$'\e[1;33m'; c_red=$'\e[1;31m'; c_off=$'\e[0m'
step() { echo; echo "${c_blue}==> $*${c_off}"; }
warn() { echo "${c_yel}!! $*${c_off}"; }
die()  { echo "${c_red}xx $*${c_off}" >&2; exit 1; }

should_run() {  # should_run <step>
  local s="$1"
  [[ -n "$ONLY" ]] && { [[ "$ONLY" == "$s" ]]; return; }
  local hit=0
  for x in "${STEPS[@]}"; do [[ "$x" == "$FROM" ]] && hit=1; [[ "$x" == "$s" ]] && { [[ $hit == 1 ]]; return; }; done
  return 1
}

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) OS=windows ;;
  Darwin) OS=mac ;;
  *) OS=linux ;;
esac

# ---------------------------------------------------------------- python
pick_python() {
  if [[ -n "${PYTHON:-}" ]]; then echo "$PYTHON"; return; fi
  if [[ -x "$ROOT/.venv/bin/python" ]]; then echo "$ROOT/.venv/bin/python"; return; fi
  if [[ -x "$ROOT/.venv/Scripts/python.exe" ]]; then echo "$ROOT/.venv/Scripts/python.exe"; return; fi
  for p in python3 python; do command -v "$p" >/dev/null 2>&1 && { echo "$p"; return; }; done
  return 1
}
has_deps() { "$1" -c "import sklearn, numpy, PIL" >/dev/null 2>&1; }

setup() {
  step "Checking requirements"
  command -v node >/dev/null || die "Node.js 22+ is required (https://nodejs.org)"
  local nv; nv="$(node -p 'process.versions.node.split(".")[0]')"
  (( nv >= 22 )) || die "Node.js 22+ required (found $(node -v))"
  echo "node $(node -v)"

  PY="$(pick_python)" || die "Python 3.10+ is required"
  if ! has_deps "$PY"; then
    warn "Python deps missing for $PY; creating .venv and installing requirements.txt"
    "$PY" -m venv "$ROOT/.venv"
    PY="$(pick_python)"
    "$PY" -m pip install -q --upgrade pip
    "$PY" -m pip install -q -r requirements.txt
  fi
  has_deps "$PY" || die "could not install Python deps (try: PYTHON=/path/to/python ./run.sh)"
  echo "python $("$PY" -c 'import sys;print(sys.version.split()[0])') ($PY)"

  if command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null; then echo "ffmpeg ok"
  else warn "ffmpeg/ffprobe not found: only needed for the --vision step (reel frames)"; fi

  mkdir -p "$IG_DATA_DIR"
  [[ -f config/collections.json ]] || cp config/collections.example.json config/collections.json
}

# ---------------------------------------------------------------- chrome
cdp_up() { curl -sf "$CDP_URL/json/version" >/dev/null 2>&1; }

find_chrome() {
  [[ -n "${CHROME:-}" ]] && { echo "$CHROME"; return; }
  local c
  case "$OS" in
    windows) for c in "/c/Program Files/Google/Chrome/Application/chrome.exe" \
                      "/c/Program Files (x86)/Google/Chrome/Application/chrome.exe" \
                      "$LOCALAPPDATA/Google/Chrome/Application/chrome.exe"; do [[ -x "$c" ]] && { echo "$c"; return; }; done ;;
    mac) c="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"; [[ -x "$c" ]] && { echo "$c"; return; } ;;
    linux) for c in google-chrome google-chrome-stable chromium chromium-browser; do command -v "$c" >/dev/null && { command -v "$c"; return; }; done ;;
  esac
  return 1
}

logged_in() {
  local r
  r="$(node scripts/cdp_eval.mjs - "fetch('/api/v1/feed/saved/posts/',{credentials:'include',headers:{'X-IG-App-ID':'936619743392459'}}).then(r=>String(r.status))" 2>/dev/null || true)"
  [[ "$r" == "200" ]]
}

open_ig_tab() {
  curl -sf "$CDP_URL/json/list" | grep -q '"url": *"https://www.instagram.com' ||
    curl -sf -X PUT "$CDP_URL/json/new?https://www.instagram.com/" >/dev/null
}

chrome() {
  step "Debug Chrome on port $CDP_PORT"
  if cdp_up; then
    echo "already running"
  else
    local bin profile
    bin="$(find_chrome)" || die "Chrome not found; set CHROME=/path/to/chrome"
    if [[ "$OS" == windows ]]; then profile="${CHROME_PROFILE:-$(cygpath -w "$HOME" 2>/dev/null || echo "$USERPROFILE")\\ChromeDebug}"
    else profile="${CHROME_PROFILE:-$HOME/ChromeDebug}"; fi
    warn "Chrome 136+ blocks debugging on the default profile; using separate profile: $profile"
    "$bin" --remote-debugging-port="$CDP_PORT" --user-data-dir="$profile" "https://www.instagram.com/" >/dev/null 2>&1 &
    disown || true
    for _ in $(seq 1 30); do cdp_up && break; sleep 1; done
    cdp_up || die "Chrome did not open port $CDP_PORT. Close all Chrome windows and retry."
    echo "started"
  fi
  open_ig_tab
  sleep 3
  until logged_in; do
    warn "Log in to Instagram in the Chrome window that just opened (do 2FA if asked)."
    read -rp "   Press Enter when you are logged in (Ctrl+C to quit)... " _
  done
  echo "logged in ✓"
}

# ---------------------------------------------------------------- pipeline
export_step() {
  step "Exporting all saved posts (paced ~1.2s/page; ~5 min per 4k posts)"
  cdp_up || die "debug Chrome is not running (./run.sh --from chrome)"
  node scripts/export_saved.mjs "$IG_DATA_DIR/all_saved.json"
  step "Downloading thumbnails for topic collages (CDN links expire, so right after export)"
  node scripts/fetch_thumbs.mjs "$IG_DATA_DIR/all_saved.json"
  if [[ ! -f "$IG_DATA_DIR/reference_export.json" ]]; then
    cp "$IG_DATA_DIR/all_saved.json" "$IG_DATA_DIR/reference_export.json"
    echo "saved reference_export.json (keeps topic ids stable on future runs)"
  fi
}

db_step() {
  step "Building SQLite database + topic model"
  local ref=()
  [[ -f "$IG_DATA_DIR/reference_export.json" ]] && ref=(--reference "$IG_DATA_DIR/reference_export.json")
  "$PY" pipeline/build_db.py --export "$IG_DATA_DIR/all_saved.json" "${ref[@]}"
}

vision_step() {
  [[ $WANT_VISION == 1 || "$ONLY" == vision ]] || { echo; echo "(vision step skipped; use --vision)"; return 0; }
  step "Vision prep: download media for uncaptioned posts and build contact sheets"
  "$PY" pipeline/make_sheets.py list
  node scripts/fetch_media.mjs "$IG_DATA_DIR/media/unclassified.txt" "$IG_DATA_DIR/media"
  "$PY" pipeline/make_sheets.py sheets -b 8
  warn "Now label data/vision/batch_N.json with a vision model per vision/INSTRUCTIONS.md,"
  warn "writing batch_N_results.jsonl next to them. Then run: ./run.sh --from merge"
}

merge_step() {
  if compgen -G "$IG_DATA_DIR/vision/batch_*_results.jsonl" >/dev/null; then
    step "Merging vision labels"
    "$PY" pipeline/merge_vision.py
  else
    echo; echo "(no vision results found; skipping merge)"
  fi
}

dashboard_step() {
  local prog; prog="$(ls -t "$IG_DATA_DIR"/ig_ideas_progress_*.json 2>/dev/null | head -1 || true)"
  if [[ -n "$prog" ]]; then
    step "Importing your latest dashboard progress + topic changes ($(basename "$prog"))"
    "$PY" pipeline/import_progress.py "$prog"
  fi
  step "Building dashboard"
  "$PY" pipeline/build_dashboard.py --out "$IG_DATA_DIR/ideas_dashboard.html"
  local f="$IG_DATA_DIR/ideas_dashboard.html"
  [[ "${NO_OPEN:-0}" == 1 ]] && return
  if cdp_up; then  # open in the debug Chrome so progress lives in the same profile
    local u; if [[ "$OS" == windows ]]; then u="file:///$(cygpath -m "$f" 2>/dev/null || echo "$f")"; else u="file://$f"; fi
    curl -sf -X PUT "$CDP_URL/json/new?$u" >/dev/null && echo "opened in debug Chrome" && return
  fi
  case "$OS" in windows) start "" "$f" ;; mac) open "$f" ;; *) xdg-open "$f" >/dev/null 2>&1 || true ;; esac
}

# ---------------------------------------------------------------- main
PY="$(pick_python || true)"
should_run setup     && setup
[[ -n "$PY" ]] && has_deps "$PY" || setup   # later steps need python even with --from
should_run chrome    && chrome
should_run export    && export_step
should_run db        && db_step
should_run vision    && vision_step
should_run merge     && merge_step
should_run dashboard && dashboard_step

step "Done"
echo "data:      $IG_DATA_DIR"
echo "database:  $IG_DATA_DIR/instagram_saved.db"
echo "dashboard: $IG_DATA_DIR/ideas_dashboard.html"
