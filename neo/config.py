"""Version info and the settings file (neollama.conf)."""
import os, re, shlex, shutil, subprocess

from .console import console


VERSION = "1.5"
REPO = "github.com/tinnth7/neollama"
CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "neollama.conf")


SETTINGS = [  # (name, default, what it does)
    ("bare", False, "Send only your messages and the replies: no instructions, examples or reminders. The AI cannot run commands or use the web"),
    ("thinking", False, "Let the model think before answering (slower, better for hard questions)"),
    ("network", True, "Let the AI search the web and open pages"),
    ("commands", True, "Let the AI suggest commands to run (you still approve each one)"),
    ("show_output", False, "Show the result of every command the AI ran"),
    ("show_stats", True, "Show seconds taken and tokens per second under each answer"),
    ("auto_detect", True, "Tell the AI what Neollama detected about this PC (desktop, settings app, distro, shell) from its built-in tables. Off = the AI must find out itself by running commands. Applies when Neollama starts"),
    ("show_goal", True, "Show the goal the AI worked out from your message (Goal: ...) before it acts"),
    ("tips", True, "Show a short hint at startup when Neollama notices a known problem (for example typing Vietnamese in kitty)"),
    ("pvl", True, "Post-Response Verification Loop (PVL): after using commands or the web, the AI checks if your goal was reached, then continues, asks you yes/no, or stops (one extra short step)"),
]


config = {name: default for name, default, _ in SETTINGS}


def setting_text(name):
    default, what = next((d, w) for n, d, w in SETTINGS if n == name)
    return f"# {what}\n{name} = {'true' if default else 'false'}\n"


def load_config():
    header = "# Neollama settings. Use true or false.\n# Changes apply to your next message.\n"
    try:
        if not os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "w") as f:
                f.write(header + "".join("\n" + setting_text(n) for n in config))
        with open(CONFIG_FILE) as f:
            lines = f.read()
        # settings added in newer versions are appended to an older file
        missing = [n for n in config if not re.search(rf"(?m)^\s*{n}\s*=", lines)]
        if missing:
            with open(CONFIG_FILE, "a") as f:
                f.write("".join("\n" + setting_text(n) for n in missing))
            lines += "".join("\n" + setting_text(n) for n in missing)
    except OSError:
        return
    for line in lines.splitlines():
        key, _, value = line.split("#")[0].partition("=")
        key, value = key.strip().lower(), value.strip().lower()
        if key in config and value in ("true", "false", "on", "off", "yes", "no", "1", "0"):
            config[key] = value in ("true", "on", "yes", "1")


def show_config():
    console.print(f"Settings file: {CONFIG_FILE}", style="dim", highlight=False)
    for key in config:
        console.print(f"  {key}: {'on' if config[key] else 'off'}", highlight=False)


def edit_config():
    load_config()                          # makes sure the file exists
    editor = (os.environ.get("VISUAL") or os.environ.get("EDITOR")
              or next((e for e in ("nano", "micro", "vim", "vi") if shutil.which(e)), None))
    try:
        if editor:
            subprocess.run(shlex.split(editor) + [CONFIG_FILE])
        else:
            subprocess.run(["xdg-open", CONFIG_FILE])
            console.print(f"Opened {CONFIG_FILE}. Save it and ask your next question.",
                          style="dim", highlight=False)
            return
    except (OSError, KeyboardInterrupt):
        console.print(f"Could not open an editor. Edit this file yourself:\n{CONFIG_FILE}",
                      highlight=False)
        return
    load_config()
    show_config()
