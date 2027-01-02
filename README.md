# Neollama

Neollama (pronounced "Ni-o-la-ma", like "Neo-lama") is a super lightweight tool written in Python to help your AI agent(s) have direct control of your computer via commands. It can also search the web and read your text files. Neollama uses `llama.cpp` as its backend.

## Install

Linux is required. The easiest way to install (or update) Neollama, a prebuilt `llama.cpp` release, `PATH` entries, and the SearXNG container image is `install.sh`:

```sh
curl -fsSL https://tinnth7.github.io/neollama/install.sh | sh
```

Optional environment flags:

```sh
curl -fsSL https://tinnth7.github.io/neollama/install.sh | BACKEND=cpu sh      # force CPU build (or BACKEND=vulkan)
curl -fsSL https://tinnth7.github.io/neollama/install.sh | SEARX=0 sh          # skip SearXNG / container setup
```

Re-running the installer updates both Neollama and `llama.cpp`. Do not run it with `sudo` (it prompts for `sudo` only when installing system packages).

### Manual / source install

```sh
git clone https://github.com/tinnth7/neollama.git
cd neollama
chmod +x neollama.sh
./neollama.sh gemma3:2b
```

Launching via `neollama.sh` (or the `neollama` symlink created by `install.sh`) is strongly recommended over running `neollama.py` directly.

### What `install.sh` sets up

* **Neollama:** `~/.local/share/neollama` (models are also stored here)
* **llama.cpp:** `~/.local/share/llama.cpp` (prebuilt nightly `ggml-org/llama.cpp` binary for `x64` or `arm64`; auto-selects `vulkan` when `/dev/dri/renderD128` and `libvulkan.so.1` are present, otherwise `cpu`)
* **Binaries:** `neollama` and `llama-*` symlinks in `~/.local/bin`
* **Shell `PATH`:** appends `~/.local/bin` to `~/.profile`, `~/.bashrc` / `~/.bash_profile` (if present), `~/.zshrc` (if `zsh` is installed), and `~/.config/fish/conf.d/neollama.fish` (if `fish` is installed)

## Dependencies

* `llama.cpp` (`llama-server` and related binaries)
* `python` / `python3`
* `python-rich` / `python3-rich`
* CLI/runtime helpers: `git`, `curl`, `wget`, `tar`, and `libgomp` / `libgomp1`
* Optional (for local SearXNG): `docker` or `podman`

`install.sh` automatically installs missing system packages via `pacman`, `apt-get`, `dnf`, or `zypper`.

## Usage

After opening a new terminal following `install.sh`:

```sh
neollama                     # pick a downloaded model and chat
neollama search gemma        # search Hugging Face (BETA) and download a model
```

Or from the repo directory:

```sh
./neollama.sh [PATH/TO/GGUF]
./neollama.sh search [query]
./neollama.sh get [URL]
```

## Commands

| Command | What it does |
| --- | --- |
| `/file PATH` | Attach a text file |
| `/regen` | New answer |
| `/nocode` | No commands or web |
| `/nonet` | No internet |
| `/bare` | Talk to the raw model: no instructions, commands or web |

### Web interface

```
./neollama.sh --web
```

Open the link it prints, on this PC or another device on your network. It shows what the agent is doing, the context window and token counts. Chats and counts are saved in `~/.local/share/neollama-data`. Use `--web-local` for this PC only, or `--web-port=8601` to change the port (default 8600), and `--modelfolder=~/models` to choose which folder's `.gguf` files the page offers (default: Neollama's folder). Anyone with the link can chat and approve commands, and the connection is not encrypted, so use it only on a network you trust.
| `/more` | More detail |
| `/nomd` | No Markdown |
| `/system` | What the AI was told about this PC |
| `/config` | Open settings |
| `/help` | Show this list |
| `/exit` | Quit |
| `Ctrl+C` | Stops an answer |

Commands can be stacked. A few examples are:

```text
/regen /nocode    regenerate the answer without commands or web
/regen /nomd      regenerate the answer without Markdown formatting
```

Without `/regen`, the AI expects a new question, so `/regen` does not need anything after it. Command order does not matter: `/regen /nomd` and `/nomd /regen` work the same.

## Attaching files

```text
/file ~/notes.txt what is this?
/file script.py /file error.log why does it crash?
/file "my notes.txt"
```

Put paths with spaces in quotes. Without a question, the AI summarizes the file. Only text files work (code, logs, notes, configs), not pictures, PDFs or Word files. Up to 6000 characters are sent per message; longer files are cut off and Neollama tells you. You can change `FILE_LIMIT` in `neo/files.py`.

## Web search

The AI can search the web and open pages. Neollama first tries a local SearXNG server (`http://127.0.0.1:8888`, with JSON format enabled), then falls back to DuckDuckGo.

`install.sh` pulls `docker.io/searxng/searxng:latest` using Docker or Podman (installing Podman if neither is available), and Neollama creates and starts the container itself. If setup fails or `SEARX=0` is used, web search falls back to DuckDuckGo.

To use another address, set `SEARX_URL`. To use another llama-server, set `LLAMA_URL`.

## Settings

Type `/config` to edit `neollama.conf`. Changes apply to your next message (`auto_detect` applies when Neollama starts).

```text
thinking       let the model think before answering (default: false)
network        let the AI search the web and open pages (default: true)
commands       let the AI suggest commands (default: true)
show_output    show the result of every command (default: false)
show_stats     show time and speed under each answer (default: true)
auto_detect    tell the AI about your desktop, distro and shell (default: true)
show_goal      show the goal the AI worked out (default: true)
tips           show hints about known problems at startup (default: true)
pvl            check whether your goal was reached after commands or web (default: true)
```

## Files

```text
neollama.sh      launcher
install.sh       Linux installer/updater (llama.cpp, Neollama, PATH, SearXNG image)
neollama.py      startup and main loop
neo/             the rest of the program (keep it next to neollama.py)
neollama.conf    settings (created automatically)
```

## Typing Vietnamese, Chinese, Japanese etc. (fcitx5)

If your input method (such as fcitx5) works in other apps but not in Neollama, the terminal is usually the cause, not Neollama. Make sure fcitx5 is running and these lines are in `/etc/environment` (log out and in afterwards):

```text
GTK_IM_MODULE=fcitx
QT_IM_MODULE=fcitx
XMODIFIERS=@im=fcitx
```

kitty needs one more line, because it talks to the input method through the ibus protocol. It must be set before kitty starts, so `env` in `kitty.conf` does not work. Put it in `/etc/environment` too:

```text
GLFW_IM_MODULE=ibus
```

To test it first, without logging out: `GLFW_IM_MODULE=ibus kitty`

Neollama prints a hint about this at startup when it sees kitty and fcitx5 without that line. You can turn hints off with `tips = false` in `neollama.conf` (or type `/config`).

## License

Neollama Repository: https://github.com/tinnth7/neollama

This application is distributed to you under the MIT license, for more, please read the [LICENSE](LICENSE) file.

**WARNING:** Neollama can execute commands on your computer. Since commands are AI-generated, they may be incorrect, destructive, or cause unexpected behavior. Always review commands before execution. Web searches and page opens run without asking, and attached files or web pages may contain text that tries to steer the AI; use `/nonet` or `/nocode` with content you don't trust. Avoid running Neollama with elevated privileges. The author is not responsible for damage caused by using this application.

Any suggestions are welcome!

Love, Lituz.\
12-24-2026 (Christmas!)