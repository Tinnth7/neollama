"""Interactive terminal UI for configuring Neollama & llama-server startup settings (advst)."""
import argparse
import curses
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))        # this file is run as a script
from neo.config import VERSION
CONFIG_FILE = ROOT / "advst.json"
DEFAULT_VULKAN_DIR = Path.home() / "llama-vulkan"
MODEL_DIRS = (Path.home() / "aimodels", ROOT)

CONTEXT_PRESETS = ["2048", "4096", "8192", "16384", "32768", "65536"]
FLASH_ATTN_OPTS = ["auto", "on", "off"]

DEFAULTS = {
    "llama_vulkan_dir": "",
    "model": "",
    "device": "auto",
    "ngl": "99",
    "ctx": "4096",
    "port": "8080",
    "threads": "auto",
    "flash_attn": "auto",
    "webui": False,
    "searx": True,
    "extra": "",
}


def find_llama_server_in_dir(base_dir: str | Path) -> Path | None:
    """Check exact paths only (no recursive directory scanning)."""
    root = Path(base_dir).expanduser()
    if not root.exists():
        return None
    if root.is_file() and root.name == "llama-server" and os.access(root, os.X_OK):
        return root
    if not root.is_dir():
        return None

    for candidate in (root / "build" / "bin" / "llama-server", root / "llama-server"):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def find_builds(saved: str = "") -> list[str]:
    """Selectable llama.cpp builds. "" means llama-server from PATH (or ./build)."""
    builds: list[str] = []
    seen: set[Path] = set()
    default = default_server()
    if default:
        builds.append("")
        seen.add(Path(default).resolve())
    for folder in (saved, str(DEFAULT_VULKAN_DIR)):
        server = find_llama_server_in_dir(folder) if folder else None
        if server and server.resolve() not in seen:
            seen.add(server.resolve())
            builds.append(str(Path(folder).expanduser()))
    return builds or [""]


def default_server() -> str | None:
    found = shutil.which("llama-server")
    if found:
        return found
    local = find_llama_server_in_dir(ROOT)
    return str(local) if local else None


def server_path(cfg: dict) -> str | None:
    if cfg["llama_vulkan_dir"]:
        found = find_llama_server_in_dir(cfg["llama_vulkan_dir"])
        return str(found) if found else None
    return default_server()


def find_models() -> list[str]:
    models: list[str] = []
    for folder in MODEL_DIRS:
        if folder.is_dir():
            models += [str(p) for p in sorted(folder.glob("*.gguf"))
                       if "mmproj" not in p.name.lower()]
    return models


def detect_devices(llama_bin: str | None) -> list[str]:
    """Return selectable -dev values: ['auto', <detected...>, 'none']."""
    devices: list[str] = ["auto"]

    if llama_bin:
        try:
            proc = subprocess.run(
                [llama_bin, "--list-devices"],
                capture_output=True,
                text=True,
                timeout=8,
            )
            output = proc.stdout + "\n" + proc.stderr
            for line in output.splitlines():
                m = re.match(r"^\s*([A-Za-z][A-Za-z0-9_]*\d+)\s*:", line)
                if m and m.group(1) not in devices:
                    devices.append(m.group(1))
        except (OSError, subprocess.SubprocessError):
            pass
    devices.append("none")
    return devices


def load_saved() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.is_file():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for key in DEFAULTS:
                    if key in data:
                        cfg[key] = data[key]
        except (OSError, json.JSONDecodeError):
            pass
    return cfg


def save_cfg(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def build_server_args(cfg: dict) -> list[str]:
    args: list[str] = []
    if cfg["model"]:
        args += ["-m", os.path.expanduser(cfg["model"])]
    if cfg["device"] and cfg["device"] != "auto":
        args += ["-dev", cfg["device"]]
    if cfg["ngl"] != "":
        args += ["-ngl", str(cfg["ngl"])]
    if cfg["ctx"]:
        args += ["-c", str(cfg["ctx"])]
    if cfg["port"]:
        args += ["--port", str(cfg["port"])]
    if cfg["threads"] and cfg["threads"] != "auto":
        args += ["-t", str(cfg["threads"])]
    if cfg["flash_attn"] in ("on", "off"):
        args += ["-fa", cfg["flash_attn"]]
    if cfg["extra"].strip():
        args += [os.path.expanduser(a) for a in shlex.split(cfg["extra"])]
    return args


def preview_quote(arg: str) -> str:
    """Shell-quote, leaving a leading ~/ outside the quotes so it still expands."""
    short = short_path(arg)
    if short.startswith("~/"):
        return "~/" + shlex.quote(short[2:])
    return shlex.quote(short)


def format_preview(cfg: dict) -> str:
    server = server_path(cfg) or "llama-server"
    return " ".join(preview_quote(a) for a in [server] + build_server_args(cfg))


def write_launch_file(path: str, cfg: dict) -> None:
    """Shell variables that neollama.sh sources. Every value is quoted."""
    args = " ".join(shlex.quote(a) for a in build_server_args(cfg))
    Path(path).write_text(
        f"ADVST_BIN={shlex.quote(server_path(cfg) or '')}\n"
        f"ADVST_ARGS=({args})\n"
        f"ADVST_WEBUI={int(cfg['webui'])}\n"
        f"ADVST_SEARX={int(cfg['searx'])}\n",
        encoding="utf-8",
    )


def short_path(path: str) -> str:
    home = str(Path.home())
    if path.startswith(home + os.sep):
        return "~" + path[len(home):]
    return path


def prompt_line(stdscr, prompt: str, initial: str) -> str | None:
    """Single-line text editor in the bottom status bar. Returns None on Esc."""
    h, w = stdscr.getmaxyx()
    buf = list(initial)
    pos = len(buf)
    curses.curs_set(1)
    try:
        while True:
            stdscr.move(h - 2, 0)
            stdscr.clrtoeol()
            line = prompt + "".join(buf)
            max_len = max(1, w - 1)
            stdscr.addnstr(h - 2, 0, line, max_len, curses.A_BOLD)
            cursor_x = min(len(prompt) + pos, max_len - 1)
            stdscr.move(h - 2, cursor_x)
            stdscr.refresh()

            ch = stdscr.get_wch()
            if ch in ("\n", "\r", curses.KEY_ENTER):
                return "".join(buf).strip()
            if ch == "\x1b":
                return None
            if ch in (curses.KEY_BACKSPACE, "\x7f", "\b"):
                if pos > 0:
                    buf.pop(pos - 1)
                    pos -= 1
            elif ch == curses.KEY_DC:
                if pos < len(buf):
                    buf.pop(pos)
            elif ch == curses.KEY_LEFT:
                pos = max(0, pos - 1)
            elif ch == curses.KEY_RIGHT:
                pos = min(len(buf), pos + 1)
            elif ch == curses.KEY_HOME:
                pos = 0
            elif ch == curses.KEY_END:
                pos = len(buf)
            elif isinstance(ch, str) and ch.isprintable():
                buf.insert(pos, ch)
                pos += 1
    finally:
        curses.curs_set(0)


def cycle_value(current: str, options: list[str], step: int) -> str:
    if not options:
        return current
    if current in options:
        idx = (options.index(current) + step) % len(options)
        return options[idx]
    return options[0]


def set_device(cfg: dict, device: str) -> None:
    """CPU only (none) implies -ngl 0; leaving it restores GPU offload."""
    if device == "none":
        cfg["ngl"] = "0"
    elif cfg["device"] == "none" and cfg["ngl"] == "0":
        cfg["ngl"] = DEFAULTS["ngl"]
    cfg["device"] = device


def run_tui(stdscr, cfg: dict, builds: list[str], models: list[str]) -> dict | None:
    devices = detect_devices(server_path(cfg))
    curses.curs_set(0)
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_CYAN, -1)
    curses.init_pair(2, curses.COLOR_GREEN, -1)
    curses.init_pair(3, curses.COLOR_YELLOW, -1)
    curses.init_pair(4, curses.COLOR_BLACK, curses.COLOR_CYAN)

    fields = [
        ("llama_vulkan_dir", "llama.cpp build", "build"),
        ("model", "Model (-m)", "model"),
        ("device", "Device (-dev)", "device"),
        ("ngl", "GPU Layers (-ngl)", "text"),
        ("ctx", "Context (-c)", "ctx"),
        ("port", "Port (--port)", "text"),
        ("threads", "Threads (-t)", "text"),
        ("flash_attn", "Flash Attn (-fa)", "fa"),
        ("webui", "Web UI", "bool"),
        ("searx", "SearXNG", "bool"),
        ("extra", "Extra flags", "text"),
        ("__start__", "▶  Start Neollama", "action"),
    ]

    idx = 0
    status = "↑/↓ move  ←/→ cycle  Enter edit/toggle  s save defaults  q quit"

    def put(y: int, x: int, text: str, attr: int = curses.A_NORMAL) -> None:
        h, w = stdscr.getmaxyx()
        if 0 <= y < h and x < w - 1:
            try:
                stdscr.addnstr(y, x, text, w - x - 1, attr)
            except curses.error:
                pass

    top = 0
    while True:
        stdscr.erase()
        h, _ = stdscr.getmaxyx()
        put(1, 2, f"Neollama v{VERSION} — Advanced Start (advst)", curses.color_pair(1) | curses.A_BOLD)
        put(2, 2, f"Detected devices: {', '.join(devices)}", curses.A_DIM)

        visible = max(1, h - 8)
        top = min(max(top, idx - visible + 1), idx)
        for row, (key, label, kind) in enumerate(fields[top:top + visible], start=top):
            y = 4 + row - top
            selected = row == idx
            if kind == "action":
                attr = curses.color_pair(4) if selected else curses.color_pair(2)
                put(y, 2, f" {label} ", attr | curses.A_BOLD)
                continue

            if kind == "bool":
                val_str = "on" if cfg[key] else "off"
            elif kind == "model":
                val_str = short_path(cfg[key]) if cfg[key] else "(←/→ pick, Enter to type a path)"
            elif kind == "build":
                val_str = short_path(cfg[key]) if cfg[key] else short_path(default_server() or "(none found)")
            else:
                val_str = str(cfg[key]) or "(none)"

            prefix = "> " if selected else "  "
            attr = curses.color_pair(4) | curses.A_BOLD if selected else curses.A_NORMAL
            put(y, 2, f"{prefix}{label:<20} {val_str}", attr)

        put(h - 3, 2, "Run: " + format_preview(cfg), curses.color_pair(3))
        put(h - 1, 2, status, curses.A_DIM)

        stdscr.refresh()
        ch = stdscr.get_wch()
        key_id, _, kind = fields[idx]

        if ch in ("q", "Q", "\x1b"):
            return None
        if ch in (curses.KEY_UP, "k"):
            idx = (idx - 1) % len(fields)
        elif ch in (curses.KEY_DOWN, "j"):
            idx = (idx + 1) % len(fields)
        elif ch in ("s", "S"):
            try:
                save_cfg(cfg)
                status = f"Saved defaults to {short_path(str(CONFIG_FILE))}"
            except OSError as exc:
                status = f"Could not save: {exc}"
        elif ch in (curses.KEY_LEFT, curses.KEY_RIGHT):
            step = -1 if ch == curses.KEY_LEFT else 1
            if kind == "device":
                set_device(cfg, cycle_value(cfg["device"], devices, step))
            elif kind == "model":
                cfg["model"] = cycle_value(cfg["model"], models, step)
            elif kind == "build":
                cfg[key_id] = cycle_value(cfg[key_id], builds, step)
                devices = detect_devices(server_path(cfg))
                if cfg["device"] not in devices:
                    set_device(cfg, "auto")
            elif kind == "ctx":
                cfg["ctx"] = cycle_value(cfg["ctx"], CONTEXT_PRESETS, step)
            elif kind == "fa":
                cfg["flash_attn"] = cycle_value(cfg["flash_attn"], FLASH_ATTN_OPTS, step)
            elif kind == "bool":
                cfg[key_id] = not cfg[key_id]
        elif ch in ("\n", "\r", curses.KEY_ENTER, " "):
            if kind == "action":
                if not server_path(cfg):
                    status = "No llama-server found. Set the llama.cpp build first."
                elif not Path(cfg["model"]).expanduser().is_file():
                    status = "Model file not found. Pick or type a .gguf path."
                else:
                    return cfg
            elif kind == "bool":
                cfg[key_id] = not cfg[key_id]
            else:
                new_val = prompt_line(stdscr, f"{fields[idx][1]}: ", str(cfg[key_id]))
                if new_val is not None:
                    if key_id == "llama_vulkan_dir":
                        if new_val and not find_llama_server_in_dir(new_val):
                            status = f"No executable llama-server in {new_val}"
                        else:
                            cfg[key_id] = str(Path(new_val).expanduser()) if new_val else ""
                            if cfg[key_id] not in builds:
                                builds.append(cfg[key_id])
                            devices = detect_devices(server_path(cfg))
                    elif key_id == "device":
                        set_device(cfg, new_val or "auto")
                    elif key_id in ("ngl", "port", "ctx") and new_val and not new_val.isdigit():
                        status = f"{fields[idx][1]} must be a number."
                    elif key_id == "threads" and new_val and new_val != "auto" and not new_val.isdigit():
                        status = "Threads must be 'auto' or a number."
                    elif key_id == "extra":
                        try:
                            shlex.split(new_val)
                            cfg[key_id] = new_val
                        except ValueError as exc:
                            status = f"Invalid flags: {exc}"
                    else:
                        cfg[key_id] = new_val or ("auto" if key_id in ("threads", "flash_attn") else "")


def main() -> int:
    parser = argparse.ArgumentParser(prog="advst")
    parser.add_argument("--out", required=True, help="launch file for neollama.sh")
    out = parser.parse_args().out

    cfg = load_saved()
    builds = find_builds(cfg["llama_vulkan_dir"])
    if cfg["llama_vulkan_dir"] not in builds:
        cfg["llama_vulkan_dir"] = builds[0]
    models = find_models()
    if not cfg["model"] and models:
        cfg["model"] = models[0]

    os.environ.setdefault("ESCDELAY", "25")  # Esc quits without a 1 s pause
    try:
        result = curses.wrapper(run_tui, cfg, builds, models)
    except KeyboardInterrupt:
        return 130
    if result is None:
        return 130

    try:
        save_cfg(result)
    except OSError:
        pass
    write_launch_file(out, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
