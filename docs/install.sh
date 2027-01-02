#!/bin/sh
# Installs Neollama (github.com/tinnth7/neollama) and the prebuilt llama.cpp.
# Run:  sh install-neollama.sh
#       curl -fsSL https://raw.githubusercontent.com/tinnth7/neollama/main/install.sh | sh
#       BACKEND=cpu sh install-neollama.sh     (or BACKEND=vulkan)
#       SEARX=0 sh install-neollama.sh         (skip SearXNG)
#       LLAMA_DIR=/path sh install-neollama.sh (where your own llama.cpp build is)
# If there is a llama-server in ~/llama-vulkan, it asks whether to use it.
# Running it again updates both.
set -eu

# everything is inside main() so a half-downloaded script runs nothing
main() {

APP="$HOME/.local/share/neollama"
LLAMA="$HOME/.local/share/llama.cpp"
BIN="$HOME/.local/bin"
REL="https://github.com/ggml-org/llama.cpp/releases"

say() { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
has() { command -v "$1" >/dev/null 2>&1; }

[ "$(id -u)" -ne 0 ] || die "run this as your normal user, not with sudo"
[ "$(uname -s)" = Linux ] || die "this script is for Linux only"

# ---- dependencies ------------------------------------------------------------
if ! { has git && has curl && has wget && has tar && has python3 &&
       python3 -c 'import rich' 2>/dev/null; }; then
    say "Installing dependencies (sudo may ask for your password)"
    if   has pacman; then sudo pacman -S --needed --noconfirm git curl wget tar python python-rich
    elif has apt-get; then sudo apt-get update && sudo apt-get install -y git curl wget tar python3 python3-rich libgomp1
    elif has dnf;    then sudo dnf install -y git curl wget tar python3 python3-rich libgomp
    elif has zypper; then sudo zypper install -y git curl wget tar python3 python3-rich libgomp1
    else die "unknown package manager: install git curl wget tar python3 python-rich yourself"
    fi
fi

# ---- llama.cpp ---------------------------------------------------------------
link_llama() {   # link every llama-* program in folder $1 into $BIN
    for f in "$1"/llama-*; do
        if [ -f "$f" ] && [ -x "$f" ]; then ln -sf "$f" "$BIN/"; fi
    done
}

# your own build, if there is one (build/bin first, then anywhere inside)
own="${LLAMA_DIR:-$HOME/llama-vulkan}"
server=""
if [ -x "$own/build/bin/llama-server" ]; then
    server="$own/build/bin/llama-server"
elif [ -d "$own" ]; then
    server=$(find -H "$own" -name llama-server -type f -perm -u+x 2>/dev/null | head -n 1)
fi

use_own=0
if [ -n "$server" ]; then
    if "$server" --version >/dev/null 2>&1; then
        say "Found your llama.cpp build: $server"
        answer=""
        # read from the terminal, so this also works with: curl ... | sh
        if (: </dev/tty) 2>/dev/null; then
            printf 'Use it instead of downloading one? [Y/n] ' >/dev/tty
            read -r answer </dev/tty || answer=n
        else
            answer=n
            echo "No terminal to ask on, so the prebuilt one will be downloaded."
        fi
        case "$answer" in
            ""|y|Y|yes|Yes) use_own=1 ;;
        esac
    else
        echo "Found $server but it does not run, so downloading the prebuilt one."
    fi
else
    echo "No llama-server found in $own"
fi

if [ "$use_own" = 1 ]; then
    mkdir -p "$BIN"
    # drop old links to the prebuilt copy so the two are not mixed
    for l in "$BIN"/llama-*; do
        if [ -L "$l" ]; then
            case "$(readlink "$l")" in "$LLAMA"/*) rm -f "$l" ;; esac
        fi
    done
    link_llama "$(cd "$(dirname "$server")" && pwd)"
else
    case "$(uname -m)" in
        x86_64)        arch=x64 ;;
        aarch64|arm64) arch=arm64 ;;
        *) die "no prebuilt llama.cpp for $(uname -m)" ;;
    esac

    if [ -z "${BACKEND:-}" ]; then
        # Vulkan uses the GPU (AMD, Intel, NVIDIA); otherwise fall back to CPU
        BACKEND=cpu
        if [ -e /dev/dri/renderD128 ] &&
           { [ -e /usr/lib/libvulkan.so.1 ] || ldconfig -p 2>/dev/null | grep -q 'libvulkan\.so\.1'; }; then
            BACKEND=vulkan
        fi
    fi
    case "$BACKEND" in
        cpu)    variant="$arch" ;;
        vulkan) variant="vulkan-$arch" ;;
        *) die "BACKEND must be cpu or vulkan" ;;
    esac

    tag=$(curl -fsSL "$REL/latest/download/nightly-tag.txt" | tr -d '[:space:]')
    case "$tag" in
        b[0-9]*) ;;
        *) die "could not find the latest llama.cpp build" ;;
    esac

    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT

    say "Downloading llama.cpp $tag ($BACKEND, $arch)"
    curl -fL --progress-bar -o "$tmp/llama.tar.gz" "$REL/download/$tag/llama-$tag-bin-ubuntu-$variant.tar.gz"
    mkdir "$tmp/llama"
    tar -xzf "$tmp/llama.tar.gz" -C "$tmp/llama" --strip-components=1
    "$tmp/llama/llama-server" --version >/dev/null 2>&1 ||
        die "the downloaded llama-server does not run here (try BACKEND=cpu)"

    mkdir -p "$BIN" "$(dirname "$LLAMA")"
    rm -rf "$LLAMA"
    mv "$tmp/llama" "$LLAMA"
    link_llama "$LLAMA"
fi

# ---- Neollama ----------------------------------------------------------------
if [ -d "$APP/.git" ]; then
    say "Updating Neollama"
    git -C "$APP" pull --ff-only --autostash
else
    say "Cloning Neollama"
    git clone https://github.com/tinnth7/neollama.git "$APP"
fi
chmod +x "$APP/neollama.sh"
ln -sf "$APP/neollama.sh" "$BIN/neollama"

# ---- SearXNG (web search), run with Podman or Docker -------------------------
# neollama creates and starts the container itself; here we only get it ready
setup_searx() {
    engine=""
    for e in docker podman; do
        if has "$e" && "$e" info >/dev/null 2>&1; then engine=$e; break; fi
    done
    if [ -z "$engine" ]; then
        if ! has podman; then
            say "Installing Podman for SearXNG"
            if   has pacman;  then sudo pacman -S --needed --noconfirm podman
            elif has apt-get; then sudo apt-get update && sudo apt-get install -y podman
            elif has dnf;     then sudo dnf install -y podman
            elif has zypper;  then sudo zypper install -y podman
            fi || return 1
        fi
        has podman && podman info >/dev/null 2>&1 || return 1
        engine=podman
    fi
    say "Downloading the SearXNG image ($engine)"
    "$engine" pull docker.io/searxng/searxng:latest
}
if [ "${SEARX:-1}" != 0 ]; then
    setup_searx || echo "SearXNG setup failed, so web search will use DuckDuckGo. Try rebooting, then run this script again."
fi

# ---- PATH --------------------------------------------------------------------
line='export PATH="$HOME/.local/bin:$PATH"'
add_path() {
    grep -qsF "$line" "$1" || printf '\n# added by install-neollama.sh\n%s\n' "$line" >> "$1"
}
add_path "$HOME/.profile"
if [ -f "$HOME/.bashrc" ]; then add_path "$HOME/.bashrc"; fi
if [ -f "$HOME/.bash_profile" ]; then add_path "$HOME/.bash_profile"; fi
if has zsh; then add_path "${ZDOTDIR:-$HOME}/.zshrc"; fi
if has fish; then   # fish is the default shell on CachyOS
    mkdir -p "$HOME/.config/fish/conf.d"
    echo 'fish_add_path -g "$HOME/.local/bin"' > "$HOME/.config/fish/conf.d/neollama.fish"
fi

say "Done. Open a NEW terminal, then:"
echo "    neollama search gemma        # find and download a model"
echo "    neollama                     # pick a downloaded model and chat"
echo "Models are kept in $APP"
}

main "$@"
