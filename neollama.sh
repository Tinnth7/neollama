#!/usr/bin/env bash
# Usage: ./neollama.sh                  pick a .gguf from this folder
#        ./neollama.sh file.gguf        use that model file
#        ./neollama.sh get URL          download a .gguf with wget (resumes if interrupted)
#        ./neollama.sh search [words]   browse GGUF models on Hugging Face, then download one
# Settings (optional): CTX=4096  NGL=99 (layers on GPU, 0 = CPU only)  PORT=8080
#                      SEARX=0 (do not start SearXNG)  SEARX_URL=http://127.0.0.1:8888
#                      HF_TOKEN=hf_xxx  (only needed for gated/private models)
cd "$(dirname "$(readlink -f "$0")")" || exit 1
me=$(basename "$0")

# ---- model downloading ------------------------------------------------------
download() {   # download URL
    local url="$1" file
    [ -n "$url" ] || { echo "Usage: ./$me get URL"; return 1; }
    command -v wget >/dev/null || { echo "wget not found. Install it first."; return 1; }
    url="${url/\/blob\//\/resolve\/}"      # a Hugging Face page link -> direct file link
    url="${url%%\?*}"                      # drop ?download=true and similar
    file="${url##*/}"
    case "$file" in
        *.gguf) ;;
        *) echo "That doesn't look like a .gguf file: $file"; return 1 ;;
    esac
    local auth=()
    [ -n "$HF_TOKEN" ] && auth=(--header "Authorization: Bearer $HF_TOKEN")
    echo "Downloading $file..."
    # .part keeps half-finished downloads out of the model picker; -c resumes them
    wget -c -q --show-progress "${auth[@]}" -O "$file.part" "$url" \
        && mv "$file.part" "$file" \
        || { echo "Download failed (rerun the same command to resume)."; return 1; }
    echo "Done. Run it with: ./$me $file"
}

search() {   # search [words]
    command -v wget >/dev/null || { echo "wget not found. Install it first."; return 1; }
    command -v python3 >/dev/null || { echo "python3 not found."; return 1; }
    local api="https://huggingface.co/api/models?filter=gguf&sort=downloads&direction=-1&limit=15"
    local auth=() repos=() files=() repo choice file
    [ -n "$HF_TOKEN" ] && auth=(--header "Authorization: Bearer $HF_TOKEN")
    [ -n "$*" ] && api+="&search=$(python3 -c 'import sys, urllib.parse as u; print(u.quote(sys.argv[1]))' "$*")"

    mapfile -t repos < <(wget -qO- "${auth[@]}" "$api" | python3 -c '
import sys, json
for m in json.load(sys.stdin):
    print(m["id"])' 2>/dev/null)
    [ ${#repos[@]} -gt 0 ] || { echo "No models found (or Hugging Face is unreachable)."; return 1; }

    echo "Top GGUF models by downloads:"
    PS3="Model number: "
    select repo in "${repos[@]}"; do [ -n "$repo" ] && break; done
    [ -n "$repo" ] || return 1

    mapfile -t files < <(wget -qO- "${auth[@]}" "https://huggingface.co/api/models/$repo/tree/main?recursive=true" | python3 -c '
import sys, json
for f in json.load(sys.stdin):
    p = f["path"]
    if f["type"] == "file" and p.endswith(".gguf") and "mmproj" not in p.lower():
        size = (f.get("lfs") or {}).get("size", f.get("size", 0))
        print(f"{p}  {size / 1e9:.2f} GB")' 2>/dev/null)
    [ ${#files[@]} -gt 0 ] || { echo "No .gguf files in $repo."; return 1; }

    echo "Files in $repo:"
    PS3="File number: "
    select choice in "${files[@]}"; do [ -n "$choice" ] && break; done
    [ -n "$choice" ] || return 1
    file="${choice%% *}"
    download "https://huggingface.co/$repo/resolve/main/$file"
}

# ---- SearXNG (web search for Neollama), run in Docker or Podman -------------
searx_url="${SEARX_URL:-http://127.0.0.1:8888}"
searx_engine="" searx_name="" searx_started=""

searx_up() { wget -q -O /dev/null -T 2 "$searx_url/" 2>/dev/null; }

searx_start() {   # starts the container and returns at once; searx_wait waits for it
    [ "${SEARX:-1}" = 0 ] && return 1
    command -v wget >/dev/null || return 1
    searx_up && return 0                              # already running
    local e name port
    for e in docker podman; do
        command -v "$e" >/dev/null && "$e" info >/dev/null 2>&1 && { searx_engine=$e; break; }
    done
    if [ -z "$searx_engine" ]; then
        echo "SearXNG: no working docker/podman (is the service running?). Using DuckDuckGo."
        return 1
    fi
    # an existing container with "searx" in its name is started as it is
    name=$("$searx_engine" ps -a --format '{{.Names}}' 2>/dev/null | grep -i searx | head -n1)
    if [ -n "$name" ]; then
        echo "Starting SearXNG ($name)..."
        "$searx_engine" start "$name" >/dev/null 2>&1 || { echo "SearXNG: could not start $name."; return 1; }
    else
        port=$(printf '%s' "$searx_url" | sed -nE 's#^[a-z]+://[^:/]+:([0-9]+).*#\1#p')
        name=searxng
        mkdir -p searxng
        if [ ! -f searxng/settings.yml ]; then
            # json must be enabled, because Neollama reads the results as JSON
            cat >searxng/settings.yml <<YML
use_default_settings: true
server:
  secret_key: "$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')"
  limiter: false
search:
  formats:
    - html
    - json
YML
        fi
        echo "Creating SearXNG (first time: this downloads the image)..."
        "$searx_engine" run -d --name "$name" -p "127.0.0.1:${port:-8888}:8080" \
            -v "$PWD/searxng:/etc/searxng:Z" docker.io/searxng/searxng:latest >/dev/null \
            || { echo "SearXNG: could not create the container."; return 1; }
    fi
    searx_name=$name searx_started=1
}

searx_wait() {
    [ -n "$searx_started" ] || return 0
    local i
    for i in $(seq 40); do searx_up && break; sleep 1; done
    if ! searx_up; then
        echo "SearXNG did not answer (see: $searx_engine logs $searx_name). Using DuckDuckGo."
        return 0
    fi
    wget -q -O /dev/null -T 10 "$searx_url/search?q=test&format=json" 2>/dev/null \
        || echo "SearXNG: JSON is off, so Neollama will use DuckDuckGo. Add 'json' under search: formats: in its settings.yml and restart it."
}

case "$1" in
    get|download) shift; download "$@"; exit $? ;;
    search|list)  shift; search "$@"; exit $? ;;
esac
# -----------------------------------------------------------------------------

command -v llama-server >/dev/null || { echo "llama-server not found. Install llama.cpp first."; exit 1; }

model="$1"
if [ -z "$model" ]; then
    shopt -s nullglob
    options=( *.gguf )
    [ ${#options[@]} -gt 0 ] || { echo "No .gguf files in $PWD (try: ./$me search)"; exit 1; }
    PS3="Model number: "
    select model in "${options[@]}"; do [ -n "$model" ] && break; done
    [ -n "$model" ] || exit 1
fi
[ -f "$model" ] || { echo "No such file: $model"; exit 1; }

cleanup() {
    kill $server 2>/dev/null
    # only stop SearXNG if this script started it
    [ -n "$searx_started" ] && "$searx_engine" stop -t 2 "$searx_name" >/dev/null 2>&1
}
trap cleanup EXIT
searx_start

port="${PORT:-8080}"
# setsid keeps Ctrl+C in the chat from reaching the server
setsid llama-server -m "$model" --port "$port" -c "${CTX:-4096}" -ngl "${NGL:-99}" \
    --jinja --no-webui  >llama.log 2>&1 &
server=$!
sleep 1
kill -0 $server 2>/dev/null || { echo "llama-server failed to start, see llama.log"; exit 1; }

searx_wait
echo "Loading $model..."
AI_MODEL="$model" LLAMA_URL="http://127.0.0.1:$port" SEARX_URL="$searx_url" python3 neollama.py
