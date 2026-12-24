"""Reads the GOAL:, RUN:, SEARCH: and OPEN: lines in the AI's replies."""
import re, shlex, shutil, subprocess


ACTIONS = ("RUN:", "SEARCH:", "OPEN:")
HIDDEN = ACTIONS + ("GOAL:",)
SEARCH_WORDS = {"search", "websearch", "web-search", "google", "ddg", "duckduckgo", "bing", "lookup"}


SHELL_WORDS = {"if", "for", "while", "until", "case", "then", "do", "done", "fi", "esac",
               "{", "}", "!", "[[", "time", "function"}


def search_in_command(cmd):
    """The model wrote RUN: search "x" instead of SEARCH: x. Returns the query, or ""."""
    first, _, rest = cmd.strip().partition(" ")
    if first.lower() not in SEARCH_WORDS or shutil.which(first) or not rest.strip():
        return ""
    try:
        return " ".join(shlex.split(rest))
    except ValueError:
        return rest.strip("\"' ")


def unknown_command(cmd):
    """The first word of the command if no such command exists on this PC, else ""."""
    parts = cmd.split()
    word = parts[0] if parts else ""
    if not re.fullmatch(r"[A-Za-z0-9_.+][A-Za-z0-9_.+-]*", word) or word in SHELL_WORDS:
        return ""      # assignments, paths, pipes and so on: let the shell decide
    found = subprocess.run(["sh", "-c", 'command -v "$1"', "_", word], capture_output=True)
    return "" if found.returncode == 0 else word


def web_action(reply):
    """Find a SEARCH: or OPEN: line. Returns (kind, argument) or None."""
    for line in reversed(reply.splitlines()):
        line = line.strip().strip("`* ")
        for kind, prefix in (("search", "SEARCH:"), ("open", "OPEN:")):
            if line.startswith(prefix) and line[len(prefix):].strip():
                return kind, line[len(prefix):].strip().strip("`* ")
    return None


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


def hidden(line, is_last):
    """Lines like RUN:/SEARCH:/OPEN:/GOAL: are not shown (also while still being written)."""
    t = line.lstrip("`* ")
    return t.startswith(HIDDEN) or (is_last and any(a.startswith(t) for a in HIDDEN))


def goal_of(reply):
    """The GOAL: line the AI wrote, or an empty string."""
    m = re.search(r"(?im)^[`* ]*GOAL:\s*(.+)$", reply)
    return m.group(1).strip("`* ") if m else ""
