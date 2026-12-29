#!/usr/bin/env bash
# Local video worker (user request 2026-12-29): consume queued rows from the
# fusion-site video_jobs ledger, run the studio engine, push the film to the
# PRIVATE dahai80/fusion-media repo, and flip the row to delivered.
#
#   scripts/local-worker.sh [--once]
#
# Required for teaching jobs: FUSION_VIDEO_KEY (put it in .worker.env next to
# this script, gitignored, or export it in the login shell). LLM calls go
# through the local fusion-gateway :11432 (model glm-5.3-flash). Marketing
# jobs run the cinetic-studio skill through the fusion-code CLI.
set -eu

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(dirname "$HERE")"                       # fusion-video repo root
SITE_DB="${FUSION_SITE_DB:-$REPO/../fusion-site/data/bench.db}"
MEDIA_DIR="${FUSION_MEDIA_DIR:-$REPO/../fusion-media}"
WORKROOT="${FUSION_VIDEO_WORKDIR:-$HOME/.fusion-video-jobs}"
# Private per-user workspace: job dirs hold films and full engine logs, so
# they must not live in world-readable /tmp (local users could read films
# or squat a job dir to swap a decoy mp4 into delivery).
POLL="${FUSION_VIDEO_POLL:-30}"
# Material uploads (site POST /api/video/uploads) land next to the site db:
# data/uploads/<ownerKey>/<file>. They are copied into the job workspace,
# consumed by the engine, and deleted from BOTH sides on job terminal state
# (hard requirement, user request 2026-12-29).
UPLOADS_DIR="$(dirname "$SITE_DB")/uploads"

[ -f "$REPO/.worker.env" ] && . "$REPO/.worker.env"

log() { echo "[worker $(date +%H:%M:%S)] $*" >&2; }

# Remote production-db mode (2026-12-30): FUSION_SITE_DB_SSH="host:/path/db"
# turns every sqlite3 call into an ssh+sudo invocation, so a second worker
# instance on the Mac can consume the PRODUCTION queue while the render
# engines stay local — the VPS cannot host manim/cinetic (issue #284 note).
# Material uploads are fetched over ssh and deleted remotely on terminal
# state; delivered films are rsynced into the production media cache so
# playback answers from disk instead of a slow GitHub fetch.
DB_SSH_HOST=""
DB_REMOTE_PATH=""
DB_MEDIA_CACHE=""
if [ -n "${FUSION_SITE_DB_SSH:-}" ]; then
    DB_SSH_HOST="${FUSION_SITE_DB_SSH%%:*}"
    DB_REMOTE_PATH="${FUSION_SITE_DB_SSH#*:}"
    DB_MEDIA_CACHE="${FUSION_MEDIA_CACHE_REMOTE:-$(dirname "$DB_REMOTE_PATH")/media-cache}"
    log "remote db mode: $DB_SSH_HOST:$DB_REMOTE_PATH"
fi

sqlite3() { # shadows the binary; call sites pass "<db> <sql>", so the SQL is
            # the LAST argument. Remote mode sends it on stdin so embedded
            # quotes never cross an extra shell layer.
    if [ -n "$DB_SSH_HOST" ]; then
        ssh -o BatchMode=yes "$DB_SSH_HOST" "sudo -n sqlite3 $(printf '%q' "$DB_REMOTE_PATH")" <<<"${*: -1}"
    else
        command sqlite3 "$SITE_DB" "${*: -1}"
    fi
}

remote_uploads_dir() { # remote mode: uploads sit next to the production db
    printf '%s' "$(dirname "$DB_REMOTE_PATH")/uploads"
}

fetch_material() { # fetch_material <relPath> <destDir> — binary-safe over ssh stdout
    local rel="$1" dest="$2" src
    if [ -n "$DB_SSH_HOST" ]; then
        src="$(remote_uploads_dir)/$rel"
        ssh -o BatchMode=yes "$DB_SSH_HOST" "sudo -n cat $(printf '%q' "$src")" > "$dest/$(basename "$rel")"
    else
        cp "$UPLOADS_DIR/$rel" "$dest/"
    fi
}

delete_remote_material() { # delete_remote_material <relPath>
    local rel="$1"
    [ -n "$DB_SSH_HOST" ] || return 0
    ssh -o BatchMode=yes "$DB_SSH_HOST" "sudo -n rm -f $(printf '%q' "$(remote_uploads_dir)/$rel")"
}

# Job ids are server-generated vj_<hex>; refuse anything else before it
# reaches a SQL statement or a path under WORKROOT.
valid_id() { case "$1" in ''|*[!A-Za-z0-9_-]*) return 1;; *) return 0;; esac; }

mark() { # mark <jobId> <status> [error] — never overwrite a delivered row
    local id="$1" status="$2" err="${3:-}"
    valid_id "$id" || { log "refusing invalid job id '$id'"; return 1; }
    sqlite3 "$SITE_DB" "update video_jobs set status='$status', error='$(echo "$err" | sed "s/'/''/g")', updated_at=datetime('now') where id='$id' and status!='delivered';"
}

pick_jobs() { # rows: id|studio|title — title flattened so '|' or newlines
              # in a visitor-supplied title cannot split into phantom rows
    sqlite3 "$SITE_DB" "select id, studio, replace(replace(title, char(10), ' '), '|', '/') from video_jobs where status='queued' order by created_at;"
}

find_film() { # find_film <dir> <markerFile> — newest non-trivial video NEWER than marker
    find "$1" -type f \( -name '*.mp4' -o -name '*.mov' \) -size +100k -newer "$2" -print0 2>/dev/null \
        | xargs -0 ls -t 2>/dev/null | head -1
}

log_tail() { # last lines of a log, flattened for the ledger error column
    tail -c 400 "$1" 2>/dev/null | tr '\n' ' ' | sed "s/'/''/g" || true
}

materials_list() { # materials_list <payloadJson> — safe relative paths, one per line
    python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for x in (d.get('materials') or []):
    if isinstance(x, str) and '/' in x and '..' not in x and not x.startswith('/'):
        print(x)
" <<<"$1" || true
}

stage_materials() { # stage_materials <jobId> <payloadJson> — copies site uploads
                    # into the job workspace; prints the dir, empty when none
    local id="$1" payload="$2" dir="$WORKROOT/$1/materials"
    local items
    items=$(materials_list "$payload")
    [ -n "$items" ] || return 0
    mkdir -p "$dir"
    chmod 700 "$dir"
    local copied=0 rel src
    while IFS= read -r rel; do
        [ -n "$rel" ] || continue
        src="$UPLOADS_DIR/$rel"
        if [ -n "$DB_SSH_HOST" ] || [ -f "$src" ]; then
            if fetch_material "$rel" "$dir" 2>/dev/null && [ -s "$dir/$(basename "$rel")" ]; then
                copied=$((copied + 1))
            else
                log "material missing on disk: $rel"
                rm -f "$dir/$(basename "$rel")"
            fi
        else
            log "material missing on disk: $rel"
        fi
    done <<<"$items"
    if [ "$copied" -gt 0 ]; then
        log "staged $copied material(s) for $id"
        echo "$dir"
    fi
}

cleanup_materials() { # cleanup_materials <jobId> <payloadJson> — hard requirement:
                      # uploaded materials die with the job, both copies
    local id="$1" payload="$2" rel
    rm -rf "$WORKROOT/$id/materials"
    while IFS= read -r rel; do
        [ -n "$rel" ] || continue
        if [ -n "$DB_SSH_HOST" ]; then
            delete_remote_material "$rel"
        else
            rm -f "$UPLOADS_DIR/$rel"
        fi
    done <<<"$(materials_list "$payload")"
    log "materials for $id deleted (job copy + site uploads)"
}

overlay_logo() { # overlay_logo <filmPath> <materialsDir> — deterministic brand
                 # mark: composite the first material onto the top-right
                 # corner with ffmpeg instead of trusting the skill to do it
    local film="$1" mdir="$2" out="${1%.*}-logo.mp4" logo
    logo=$(find "$mdir" -maxdepth 1 -type f \( -name '*.png' -o -name '*.jpg' -o -name '*.jpeg' -o -name '*.webp' \) | sort | head -1)
    [ -n "$logo" ] || { echo "$film"; return; }
    if ffmpeg -y -i "$film" -i "$logo" -filter_complex \
        "[1:v]scale='min(iw*0.12,240)':-1[wm];[0:v][wm]overlay=W-w-40:40" \
        -c:v libx264 -crf 18 -preset veryfast -c:a copy "$out" \
        > "${1%.*}-overlay.log" 2>&1 && [ -s "$out" ]; then
        log "logo composited onto $(basename "$film")"
        echo "$out"
    else
        log "logo overlay failed, delivering unbranded film (see ${1%.*}-overlay.log)"
        echo "$film"
    fi
}

run_teaching() { # run_teaching <jobId> <title> <materialsDir>
    local id="$1" title="$2" mats="${3:-}"
    local dir="$WORKROOT/$id"
    mkdir -p "$dir"
    chmod 700 "$dir"
    local marker="$dir/.start"
    touch "$marker"
    # LLM traffic goes through the LOCAL fusion-gateway (:11432, OpenAI-
    # compatible) so gateway metering sees the spend; key comes from
    # FUSION_VIDEO_KEY (.worker.env or login shell env).
    [ -n "${FUSION_VIDEO_KEY:-}" ] || { mark "$id" failed "FUSION_VIDEO_KEY missing (.worker.env)"; return 1; }
    # Materials reach the Manim codegen prompt as ImageMobject-able absolute
    # paths (agent.py reads FUSION_VIDEO_MATERIALS).
    if [ -n "$mats" ]; then
        export FUSION_VIDEO_MATERIALS="$(find "$mats" -maxdepth 1 -type f | sort | tr '\n' ':' | sed 's/:$//')"
        log "teaching $id: injecting $(find "$mats" -maxdepth 1 -type f | wc -l | tr -d ' ') material(s)"
    fi
    log "teaching $id: start pipeline for '$title'"
    local rc=0
    ( cd "$REPO/src" && \
        GLM_API_KEY="$FUSION_VIDEO_KEY" \
        CLAUDE_BASE_URL="${FUSION_VIDEO_BASE_URL:-http://127.0.0.1:11432/v1}" \
        CLAUDE_MODEL="${FUSION_VIDEO_MODEL:-glm-5.3-flash}" \
        sh run_glm_fusion.sh --knowledge_point "$title" --max_concepts 1 \
        > "$dir/engine.log" 2>&1 ) || rc=$?
    [ -n "$mats" ] && unset FUSION_VIDEO_MATERIALS
    if [ "$rc" -ne 0 ]; then
        mark "$id" failed "engine exit $rc: $(log_tail "$dir/engine.log")"
        return 1
    fi
    local film
    film=$(find_film "$REPO/src/CASES" "$marker")
    [ -n "$film" ] || { mark "$id" failed "engine produced no film (see $dir/engine.log)"; return 1; }
    echo "$film"
}

sync_skill() { # install/refresh the vendored cinetic-studio skill for fusion-code
    local src="$REPO/skills/cinetic-studio"
    local dst="$HOME/.fusion-code/skills/cinetic-studio"
    [ -d "$src" ] || { log "vendored cinetic-studio skill missing at $src"; return 1; }
    mkdir -p "$(dirname "$dst")"
    rm -rf "$dst"
    cp -R "$src" "$dst"
    log "cinetic-studio skill synced to $dst"
}

run_marketing() { # run_marketing <jobId> <title> <payloadJson> <materialsDir>
    local id="$1" title="$2" payload="$3" mats="${4:-}"
    local dir="$WORKROOT/$id"
    mkdir -p "$dir"
    chmod 700 "$dir"
    local marker="$dir/.start"
    touch "$marker"
    sync_skill || { mark "$id" failed "cinetic-studio skill missing"; return 1; }
    local brief
    brief=$(python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('detail') or '')" <<<"$payload" 2>/dev/null || echo "")
    log "marketing $id: start cinetic run for '$title'"
    local rc=0
    ( cd "$dir" && fusion-code -p "$title. ${brief} Use the cinetic-studio skill to produce one finished film in this directory." \
        --permission-mode bypassPermissions --max-duration 7200 \
        > "$dir/agent.log" 2>&1 ) || rc=$?
    if [ "$rc" -ne 0 ]; then
        mark "$id" failed "cinetic exit $rc: $(log_tail "$dir/agent.log")"
        return 1
    fi
    local film
    film=$(find_film "$dir" "$marker")
    [ -n "$film" ] || { mark "$id" failed "cinetic run produced no film (see $dir/agent.log)"; return 1; }
    if [ -n "$mats" ]; then
        film=$(overlay_logo "$film" "$mats")
    fi
    echo "$film"
}

deliver() { # deliver <jobId> <studio> <filmPath>
    local id="$1" studio="$2" film="$3"
    local dest="deliveries/$studio/$id.${film##*.}"
    mkdir -p "$MEDIA_DIR/deliveries/$studio"
    cp "$film" "$MEDIA_DIR/$dest"
    git -C "$MEDIA_DIR" add "$dest"
    git -C "$MEDIA_DIR" -c user.name=fusion-worker -c user.email=worker@fusion.local \
        commit -q -m "deliver $studio film $id" || true
    # origin may have moved (second worker or a manual push); rebase our
    # delivery commit on top instead of failing the whole job.
    git -C "$MEDIA_DIR" pull --rebase -q origin main || true
    git -C "$MEDIA_DIR" push -q origin main
    # Remote (production) mode: seed the production media cache so playback
    # answers from disk instead of a slow CN-to-GitHub fetch.
    if [ -n "$DB_SSH_HOST" ]; then
        ssh -o BatchMode=yes "$DB_SSH_HOST" "sudo -n mkdir -p $(printf '%q' "$DB_MEDIA_CACHE/deliveries/$studio")" || true
        rsync -az --rsync-path="sudo rsync" -e "ssh -o BatchMode=yes" \
            "$film" "$DB_SSH_HOST:$DB_MEDIA_CACHE/$dest" || log "cache seed failed for $id (GitHub fallback still serves it)"
    fi
    sqlite3 "$SITE_DB" "update video_jobs set artifact_path='$dest', status='delivered', error='', updated_at=datetime('now') where id='$id';"
    log "delivered $id -> $dest"
}

process_one() { # process_one <id> <studio> <title>
    local id="$1" studio="$2" title="$3"
    mark "$id" running
    local payload film="" mats=""
    payload=$(sqlite3 "$SITE_DB" "select payload from video_jobs where id='$id';")
    mats=$(stage_materials "$id" "$payload") || true
    if [ "$studio" = "video" ]; then
        film=$(run_teaching "$id" "$title" "$mats") || true
    else
        film=$(run_marketing "$id" "$title" "$payload" "$mats") || true
    fi
    if [ -n "$film" ]; then
        deliver "$id" "$studio" "$film" || mark "$id" failed "delivery failed (git push)"
    fi
    # Hard requirement (user request 2026-12-29): uploaded materials are
    # deleted as soon as the job reaches a terminal state, success or not.
    cleanup_materials "$id" "$payload"
}

process_one_safe() { # crash guard: any unhandled failure leaves the row failed, never running
    local id="$1"
    process_one "$@" || mark "$id" failed "worker crashed while processing this job"
}

main() {
    mkdir -p "$WORKROOT"
    chmod 700 "$WORKROOT"
    [ -d "$MEDIA_DIR/.git" ] || { echo "fusion-media clone missing at $MEDIA_DIR" >&2; exit 1; }
    [ -f "$SITE_DB" ] || { echo "site db missing at $SITE_DB" >&2; exit 1; }
    while true; do
        jobs=$(pick_jobs)
        if [ -n "$jobs" ]; then
            while IFS='|' read -r id studio title; do
                [ -n "$id" ] || continue
                valid_id "$id" || { log "skipping malformed queue row id='$id'"; continue; }
                process_one_safe "$id" "$studio" "$title"
            done <<<"$jobs"
        fi
        [ "${1:-}" = "--once" ] && { log "once mode: queue drained"; break; }
        sleep "$POLL"
    done
}

main "$@"
