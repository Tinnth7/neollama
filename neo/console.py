"""The one rich Console that every module prints to."""
import sys

try:
    from rich.console import Console
except ImportError:
    sys.exit("Neollama needs python-rich (for Markdown support), but it is not installed.\n"
             "Install it with one of these, then run Neollama again:\n"
             "  Arch / CachyOS:  sudo pacman -S python-rich\n"
             "  Debian / Ubuntu: sudo apt install python3-rich\n"
             "  Any distro:      pip install rich")


console = Console()
