#!/usr/bin/env bash
# Local video worker (user request 2026-12-29): consume queued rows from the
# fusion-site video_jobs ledger, run the studio engine, push the film to the
# PRIVATE dahai80/fusion-media repo, and flip the row to delivered.
#
#   scripts/local-worker.sh [--once]
#
# Required for teaching jobs: GLM_API_KEY (put it in .worker.env next to this
# script, gitignored). Marketing jobs run the cinetic-studio skill through
# the claude CLI. Token metering moves to fusion-gateway via #999; until it
# lands, usage is only logged, never metered here.
set -eu

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(dirname "$HERE")"                       # fusion-video repo root
SITE_DB="${FUSION_SITE_DB:-$REPO/../fusion-site/data/bench.db}"
MEDIA_DIR="${FUSION_MEDIA_DIR:-$REPO/../fusion-media}"
WORKROOT="${FUSION_VIDEO_WORKDIR:-/tmp/fusion-video-jobs}"
POLL="${FUSION_VIDEO_POLL:-30}"

[ -f "$REPO/.worker.env" ] && . "$REPO/.worker.env"

log() { echo "[worker $(date +%H:%M:%S)] $*"; }

mark() { # mark <jobId> <status> [error]
    local id="$1" status="$2" err="${3:-}"
    sqlite3 "$SITE_DB" "update video_jobs set status='$status', error='$(echo "$err" | sed "s/'/''/g")', updated_at=datetime('now') where id='$id';"
}

pick_jobs() { # rows: id|studio|title
    sqlite3 "$SITE_DB" "select id, studio, title from video_jobs where status='queued' order by created_at;"
}

find_film() { # newest non-trivial video under a directory
    find "$1" -type f \( -name '*.mp4' -o -name '*.mov' \) -size +1M -print0 2>/dev/null \
        | xargs -0 ls -t 2>/dev/null | head -1
}

run_teaching() { # run_teaching <jobId> <title>
    local id="$1" title="$2"
    local dir="$WORKROOT/$id"
    mkdir -p "$dir"
    [ -n "${GLM_API_KEY:-}" ] || { mark "$id" failed "GLM_API_KEY missing (.worker.env)"; return 1; }
    log "teaching $id: start pipeline for '$title'"
    ( cd "$REPO/src" && GLM_API_KEY="$GLM_API_KEY" \
        sh run_glm_fusion.sh --knowledge_point "$title" --max_concepts 1 \
        > "$dir/engine.log" 2>&1 ) || true
    local film
    film=$(find_film "$REPO/src/CASES")
    [ -n "$film" ] || { mark "$id" failed "engine produced no film (see $dir/engine.log)"; return 1; }
    echo "$film"
}

run_marketing() { # run_marketing <jobId> <title> <payloadJson>
    local id="$1" title="$2" payload="$3"
    local dir="$WORKROOT/$id"
    mkdir -p "$dir"
    local brief
    brief=$(python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('detail') or '')" <<<"$payload" 2>/dev/null || echo "")
    log "marketing $id: start cinetic run for '$title'"
    ( cd "$dir" && claude -p "$title. ${brief} Use the cinetic-studio skill to produce one finished film in this directory." \
        --permission-mode bypassPermissions --max-turns 60 \
        > "$dir/agent.log" 2>&1 ) || true
    local film
    film=$(find_film "$dir")
    [ -n "$film" ] || { mark "$id" failed "cinetic run produced no film (see $dir/agent.log)"; return 1; }
    echo "$film"
}

deliver() { # deliver <jobId> <studio> <filmPath>
    local id="$1" studio="$2" film="$3"
    local dest="deliveries/$studio/$id.${film##*.}"
    cp "$film" "$MEDIA_DIR/$dest"
    git -C "$MEDIA_DIR" add "$dest"
    git -C "$MEDIA_DIR" -c user.name=fusion-worker -c user.email=worker@fusion.local \
        commit -q -m "deliver $studio film $id" || true
    git -C "$MEDIA_DIR" push -q origin main
    sqlite3 "$SITE_DB" "update video_jobs set artifact_path='$dest', status='delivered', error='', updated_at=datetime('now') where id='$id';"
    log "delivered $id -> $dest"
}

process_one() { # process_one <id> <studio> <title>
    local id="$1" studio="$2" title="$3"
    mark "$id" running
    local payload film=""
    payload=$(sqlite3 "$SITE_DB" "select payload from video_jobs where id='$id';")
    if [ "$studio" = "video" ]; then
        film=$(run_teaching "$id" "$title") || true
    else
        film=$(run_marketing "$id" "$title" "$payload") || true
    fi
    if [ -n "$film" ]; then
        deliver "$id" "$studio" "$film"
    fi
}

main() {
    [ -d "$MEDIA_DIR/.git" ] || { echo "fusion-media clone missing at $MEDIA_DIR" >&2; exit 1; }
    [ -f "$SITE_DB" ] || { echo "site db missing at $SITE_DB" >&2; exit 1; }
    while true; do
        jobs=$(pick_jobs)
        if [ -n "$jobs" ]; then
            while IFS='|' read -r id studio title; do
                [ -n "$id" ] || continue
                process_one "$id" "$studio" "$title"
            done <<<"$jobs"
        fi
        [ "${1:-}" = "--once" ] && { log "once mode: queue drained"; break; }
        sleep "$POLL"
    done
}

main "$@"
