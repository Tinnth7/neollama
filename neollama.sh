#!/usr/bin/env bash
# Usage: ./run.sh                    pick from a list
#        ./run.sh file.gguf          use a model file
#        ./run.sh name               use an Ollama model, e.g. gemma3:1b
cd "$(dirname "$(readlink -f "$0")")" || exit 1

# start Ollama if it is not already running
if ! ollama list >/dev/null 2>&1; then
    echo "Starting Ollama..."
    OLLAMA_MODELS="$PWD" setsid nohup ollama serve >ollama.log 2>&1 &
    for _ in $(seq 30); do ollama list >/dev/null 2>&1 && break; sleep 1; done
    ollama list >/dev/null 2>&1 || { echo "Ollama did not start, see ollama.log"; exit 1; }
fi

choice="$1"
if [ -z "$choice" ]; then
    shopt -s nullglob
    options=( *.gguf )
    while read -r name _; do options+=( "$name" ); done < <(ollama list | tail -n +2)
    [ ${#options[@]} -gt 0 ] || { echo "No models found."; exit 1; }
    PS3="Model number: "
    select choice in "${options[@]}"; do [ -n "$choice" ] && break; done
    [ -n "$choice" ] || exit 1
fi

if [[ "$choice" == *.gguf ]]; then
    [ -f "$choice" ] || { echo "No such file: $choice"; exit 1; }
    model=$(basename "$choice" .gguf | tr 'A-Z' 'a-z' | tr -c 'a-z0-9._\n-' '-')
    if ! ollama show "$model" >/dev/null 2>&1; then
        echo "Importing $choice (first time only)..."
        printf 'FROM %s\n' "$(readlink -f "$choice")" >Modelfile
        ollama create "$model" -f Modelfile || exit 1
    fi
else
    model="$choice"
    ollama show "$model" >/dev/null 2>&1 || ollama pull "$model" || exit 1
fi

AI_MODEL="$model" exec python3 agent.py
