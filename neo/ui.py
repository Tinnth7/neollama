"""Everything drawn on the terminal: banner, help, input field, questions."""
import readline  # noqa: F401  (gives input() line editing)
import shutil, sys

from rich import box
from rich.cells import cell_len
from rich.table import Table
from rich.text import Text

from .console import console


GREEN, CYAN, YELLOW = "\033[32m", "\033[36m", "\033[33m"
BOLD, RESET = "\033[1m", "\033[0m"


BANNER = r"""
 _   _            _ _
| \ | | ___  ___ | | | __ _ _ __ ___   __ _
|  \| |/ _ \/ _ \| | |/ _` | '_ ` _ \ / _` |
| |\  |  __/ (_) | | | (_| | | | | | | (_| |
|_| \_|\___|\___/|_|_|\__,_|_| |_| |_|\__,_|
""".lstrip("\n")


COMMANDS = [("/file PATH", "Attach a text file"),
            ("/regen", "New answer"),
            ("/nocode", "No commands or web"),
            ("/nonet", "No internet"),
            ("/bare", "Talk to the raw model"),
            ("/more", "More detail"),
            ("/nomd", "No Markdown"),
            ("/system", "What the AI was told about this PC"),
            ("/config", "Open settings"),
            ("/help", "Show this list"),
            ("/exit", "Quit"),
            ("Ctrl+C", "Stops an answer")]


def show_help():
    table = Table(box=box.ROUNDED, border_style="dim", header_style="bold")
    table.add_column("Command", no_wrap=True)
    table.add_column("What it does")
    for name, desc in COMMANDS:
        table.add_row(name, desc)
    console.print(table)
    console.print("Commands can be stacked (e.g. /regen /nocode means regenerate without "
                  "using any command or web search).", style="dim", highlight=False)


LABEL_W = 6                       # width of the "You :" / "AI  :" column


# input field: bold white text on green #39AC00 (truecolor). Other options:
#   "\033[1;97;48;5;34m"   bold white on 256-color green (if truecolor is unsupported)
#   "\033[1;97;48;5;22m"   bold white on dark green
FIELD = "\033[1;97;48;2;57;172;0m"


INPUT_LABEL = "You : "
SHOWN = {"ai": False}             # has "AI  :" been printed for this question yet?


def block(label, content, label_style):
    """A label on the left and text on the right; wrapped lines stay under the text."""
    grid = Table.grid(expand=True)
    grid.add_column(width=LABEL_W, no_wrap=True)
    grid.add_column(ratio=1)
    grid.add_row(Text(label, style=label_style), content)
    return grid


def note(text, style="dim"):
    console.print(block("", Text(text, style=style), style))


def read_user_input():
    """The input field: a green bar with white text. Returns the typed line."""
    if not sys.stdin.isatty():
        print()
        return input()
    width = shutil.get_terminal_size().columns
    print(f"\n{FIELD}{' ' * width}{RESET}\r", end="", flush=True)
    try:
        line = input(f"\001{FIELD}\002{INPUT_LABEL}")
    finally:
        print(RESET, end="", flush=True)
    rows = (cell_len(INPUT_LABEL) + cell_len(line)) // width + 1
    print(f"\033[{rows}A\r\033[J", end="", flush=True)   # remove the bar again
    return line


def paint(codes):
    # \001 and \002 tell readline that color codes take no space on screen
    return f"\001{codes}\002"


def confirm(text, hint="[y/N]"):
    """A yes/no question in the AI's voice. Returns True, False, or None if stopped."""
    text = "".join(c for c in text if c.isprintable())
    label = "" if SHOWN["ai"] else "AI  :"
    SHOWN["ai"] = True
    try:
        ok = input(f"{paint(CYAN + BOLD)}{label:<{LABEL_W}}{paint(RESET + YELLOW)}"
                   f"{text} {hint}: {paint(RESET)}")
    except KeyboardInterrupt:
        print(RESET)
        note("(stopped)")
        return None
    return ok.strip().lower() == "y"
