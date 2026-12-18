#!/usr/bin/env bash
# Usage: ./run.sh                pick a .gguf from this folder
#        ./run.sh file.gguf      use that model file
# Settings (optional): CTX=4096  NGL=99 (layers on GPU, 0 = CPU only)  PORT=8080
cd "$(dirname "$(readlink -f "$0")")" || exit 1
command -v llama-server >/dev/null || { echo "llama-server not found. Install llama.cpp first."; exit 1; }

model="$1"
if [ -z "$model" ]; then
    shopt -s nullglob
    options=( *.gguf )
    [ ${#options[@]} -gt 0 ] || { echo "No .gguf files in $PWD"; exit 1; }
    PS3="Model number: "
    select model in "${options[@]}"; do [ -n "$model" ] && break; done
    [ -n "$model" ] || exit 1
fi
[ -f "$model" ] || { echo "No such file: $model"; exit 1; }

port="${PORT:-8080}"
# setsid keeps Ctrl+C in the chat from reaching the server
setsid llama-server -m "$model" --port "$port" -c "${CTX:-4096}" -ngl "${NGL:-99}" \
    --jinja --no-webui  >llama.log 2>&1 &
server=$!
trap 'kill $server 2>/dev/null' EXIT
sleep 1
kill -0 $server 2>/dev/null || { echo "llama-server failed to start, see llama.log"; exit 1; }

echo "Loading $model..."
AI_MODEL="$model" LLAMA_URL="http://127.0.0.1:$port" python3 neollama.py
