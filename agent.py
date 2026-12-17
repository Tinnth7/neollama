import json, os, platform, random, re, readline, shutil, subprocess, sys, time, urllib.request

try:
    from rich import box
    from rich.console import Console
    from rich.live import Live
    from rich.markdown import Markdown
    from rich.table import Table
    from rich.text import Text
except ImportError:
    sys.exit("Neollama needs python-rich (for Markdown support), but it is not installed.\n"
             "Install it with one of these, then run Neollama again:\n"
             "  Arch / CachyOS:  sudo pacman -S python-rich\n"
             "  Debian / Ubuntu: sudo apt install python3-rich\n"
             "  Any distro:      pip install rich")

MODEL = os.environ.get("AI_MODEL", "mygemma")
console = Console()
GREEN, CYAN, YELLOW = "\033[32m", "\033[36m", "\033[33m"
BOLD, RESET = "\033[1m", "\033[0m"

VERSION = "1.0"
REPO = "github.com/tinnth7/neollama"
BANNER = r"""
 _   _            _ _
| \ | | ___  ___ | | | __ _ _ __ ___   __ _
|  \| |/ _ \/ _ \| | |/ _` | '_ ` _ \ / _` |
| |\  |  __/ (_) | | | (_| | | | | | | (_| |
|_| \_|\___|\___/|_|_|\__,_|_| |_| |_|\__,_|
""".lstrip("\n")
FLAGS = {"/regen", "/nocode", "/more", "/nomd", "/help", "/exit"}
REMINDER = "\n\n[Reminder: you CAN run commands here. If you need one, end with a RUN: line.]"
NOCODE = ("\n\n[Do not run or suggest commands this time. Answer only from this "
          "conversation and what you already know. If you don't know, say so.]")
MORE = "\n\n[Answer in more detail than usual.]"
NOMD = "\n\n[Answer in plain text, without Markdown.]"
COMMANDS = [("/regen", "New answer"),
            ("/nocode", "No commands"),
            ("/more", "More detail"),
            ("/nomd", "No Markdown"),
            ("/help", "Show this list"),
            ("/exit", "Quit"),
            ("Ctrl+C", "Stops an answer")]


def show_help():
    table = Table(box=box.ROUNDED, border_style="dim", header_style="bold")
    table.add_column("Command", style="bold green", no_wrap=True)
    table.add_column("What it does")
    for name, desc in COMMANDS:
        table.add_row(name, desc)
    console.print(table)
    console.print("[bold yellow]NOTICE:[/] Commands can be stacked (e.g. /regen /nocode means "
                  "regenerate without using any command/code.)")


def paint(codes):
    # \001 and \002 tell readline that color codes take no space on screen
    return f"\001{codes}\002"


SYSTEM = f"""You are a helpful assistant on a {platform.system()} computer. Chat in plain text.
Only when you need to run a shell command, write one short sentence, then a last line like this:
RUN: the command
For greetings, thanks and general questions, do not write a RUN line.
To find the desktop environment, use: echo $XDG_CURRENT_DESKTOP"""

history = [{"role": "system", "content": SYSTEM},
           # one example, so the model copies the format
           {"role": "user", "content": "how much memory is free?"},
           {"role": "assistant", "content": "I'll check the memory.\nRUN: free -h"}]


def find_command(reply):
    """Find the command in a reply, even if the model forgot to write RUN:."""
    for line in reversed(reply.splitlines()):
        line = line.strip().strip("`* ")
        if line.startswith("RUN:"):
            return line[4:].strip().strip("`* ")
    block = re.search(r"```\w*\n(.+?)\n\s*```", reply, re.S)
    if block and "\n" not in block.group(1).strip():
        return block.group(1).strip()
    only = reply.strip().strip("`")
    if only and "\n" not in only and len(only.split()) <= 6 and shutil.which(only.split()[0]):
        return only
    return ""


def ask(messages, on_text=None, regen=False, limit=800, stats=None):
    options = {"temperature": 0.8 if regen else 0, "num_ctx": 4096, "num_predict": limit}
    if regen:
        options["seed"] = random.randrange(1_000_000)  # so the answer can differ
    body = json.dumps({"model": MODEL, "messages": messages, "stream": True,
                       "think": False, "keep_alive": "30m", "options": options}).encode()
    req = urllib.request.Request("http://localhost:11434/api/chat", body,
                                 {"Content-Type": "application/json"})
    reply = ""
    with urllib.request.urlopen(req) as res:
        for line in res:          # the answer arrives piece by piece
            data = json.loads(line)
            piece = data.get("message", {}).get("content", "")
            if data.get("done") and stats is not None:  # last chunk has the speed info
                stats["tokens"] = data.get("eval_count", 0)
                stats["secs"] = data.get("eval_duration", 0) / 1e9
            reply += piece
            if on_text:
                on_text(piece)
    return reply


def turn(content, flags):
    """Send one message, print the answer. Returns (command, was_stopped)."""
    history.append({"role": "user", "content": content})
    start = time.time()
    text, stopped = "", False
    stats = {}

    def render():
        lines = text.split("\n")
        # hide RUN: lines, including one that is only partly written
        keep = [l for i, l in enumerate(lines)
                if not l.lstrip("`* ").startswith("RUN:")
                and not (i == len(lines) - 1 and "RUN:".startswith(l.lstrip("`* ")))]
        shown = "\n".join(keep)
        if "/nomd" in flags:
            plain = re.sub(r"(?m)^```\w*\n?|\*\*|^#+ |`", "", shown)
            return Text(plain, style="cyan")
        return Markdown(shown, style="cyan")

    print(f"{CYAN}{BOLD}AI:{RESET}")
    try:
        with Live(render(), console=console, refresh_per_second=8) as live:
            def show(piece):
                nonlocal text
                text += piece
                live.update(render())

            ask(history, show, "/regen" in flags, 1600 if "/more" in flags else 800, stats)
    except KeyboardInterrupt:
        stopped = True
    if stopped:
        info = "(stopped)"
    else:
        info = f"({time.time() - start:.1f}s"
        if stats.get("secs"):
            info += f" · {stats['tokens'] / stats['secs']:.1f} tok/s"
        info += ")"
    console.print(info, style="dim")
    history.append({"role": "assistant", "content": text})
    return ("" if stopped else find_command(text)), stopped


def answer(question, flags, old_output):
    """Handle one question. Returns the output of the command it ran, if any."""
    extra = NOCODE if "/nocode" in flags else REMINDER
    if "/more" in flags:
        extra += MORE
    if "/nomd" in flags:
        extra += NOMD
    if "/nocode" in flags and old_output:
        extra += f"\n\n[Output of a command already run:\n{old_output}]"

    cmd, stopped = turn(question + extra, flags)
    # keep one-time instructions out of the memory of later messages
    history[-2]["content"] = question

    if stopped or not cmd:
        return old_output if "/nocode" in flags else ""
    if "/nocode" in flags:
        console.print("(it tried to use a command, skipped)", style="dim")
        return old_output

    print(f"{YELLOW}{BOLD}AI wants to run:{RESET}{YELLOW} {cmd}{RESET}")
    try:
        ok = input(f"{paint(YELLOW + BOLD)}Run it? [y/N] {paint(RESET)}").strip().lower()
        if ok != "y":
            history.append({"role": "user", "content": "I did not run that command."})
            return ""
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           errors="replace")
    except KeyboardInterrupt:
        print(RESET + "\n(stopped)")
        return ""
    out = (r.stdout + r.stderr).strip() or f"(no output, exit code {r.returncode})"
    # the raw output stays hidden; the AI summarises it below

    follow = f"Command output:\n{out[-1500:]}\n\nAnswer my question from this. Do not write a RUN line."
    follow += (MORE if "/more" in flags else "") + (NOMD if "/nomd" in flags else "")
    turn(follow, flags)
    return out[-1500:]


def main():
    # fall back to plain text if the terminal is narrower than the art
    art_width = max(len(l) for l in BANNER.splitlines())
    title = BANNER if console.width > art_width else "Neollama\n"
    print(f"{BOLD}{CYAN}{title}{RESET}v{VERSION} - {REPO}\n\n"
          'Type "/help" for command list.')
    with console.status(f"Loading {MODEL}...", spinner="dots"):
        ask([])  # load it now so the first request is faster
    last = None  # (question, history before it, command output)

    while True:
        try:
            line = input(f"\n{paint(GREEN + BOLD)}You: ").strip()
        except KeyboardInterrupt:
            print(RESET + "\n(type /exit to quit)")
            continue
        print(RESET, end="")

        words = line.split()
        flags = {w.lower() for w in words if w.lower() in FLAGS}
        question = line
        for flag in FLAGS:
            question = re.sub(rf"(?i)(?<!\S){flag}(?!\S)", "", question)
        question = question.strip()

        if "/exit" in flags:
            break
        if "/help" in flags:
            show_help()
            continue

        old_output = ""
        if "/regen" in flags:
            if not last:
                print("Nothing to regenerate yet.")
                continue
            old_question, before, old_output = last
            history[:] = before                    # forget the old answer
            question = f"{old_question}\n{question}".strip()
        elif not question:
            if flags:
                print("Add a question, or use it with /regen.")
            continue
        elif last:
            old_output = last[2] if "/nocode" in flags else ""

        if len(history) > 21:         # forget the oldest messages now and then
            del history[3:-10]

        before = list(history)
        last = (question, before, old_output)
        output = answer(question, flags, old_output)
        last = (question, before, output)


try:
    main()
except EOFError:
    print(RESET)
except KeyboardInterrupt:
    print(RESET)
except OSError as e:
    print(RESET + f"\nCan't reach Ollama: {e}")
print("Bye")
