"""Neollama: start it with  python3 neollama.py"""
import os, re, shutil, subprocess, sys, urllib.error

# imported first: it explains how to install python-rich if it is missing
from neo.console import console

from rich.text import Text

from neo import prompts
from neo.agent import answer
from neo.config import REPO, VERSION, config, edit_config, load_config
from neo.files import read_files, take_files
from neo.llm import MODEL, wait_for_server
from neo.ui import BANNER, BOLD, CYAN, RESET, SHOWN, block, note, read_user_input, show_help


FLAGS = {"/regen", "/nocode", "/more", "/nomd", "/nonet", "/bare", "/system", "/config", "/help", "/exit"}


def input_method_hint():
    """kitty ignores fcitx5 unless GLFW_IM_MODULE=ibus is set before kitty starts."""
    if not config["tips"] or not os.environ.get("KITTY_WINDOW_ID") \
            or os.environ.get("GLFW_IM_MODULE") or not shutil.which("pgrep"):
        return
    if subprocess.run(["pgrep", "-x", "fcitx5"], capture_output=True).returncode == 0:
        console.print("Tip: can't type Vietnamese, Chinese or Japanese here (kitty + fcitx5)? Add "
                      "GLFW_IM_MODULE=ibus to /etc/environment, then log out and in. "
                      "(Hide tips: /config)", style="dim", highlight=False)


def main():
    load_config()
    if not config["auto_detect"]:
        prompts.use_own_detection()
    if any(a.startswith("--web") for a in sys.argv[1:]):
        from neo import web_ui
        web_ui.serve(sys.argv[1:])
        return
    # fall back to plain text if the terminal is narrower than the art
    art_width = max(len(l) for l in BANNER.splitlines())
    title = BANNER if console.width > art_width else "Neollama\n"
    print(f"{BOLD}{CYAN}{title}{RESET}v{VERSION} - {REPO}\n\n"
          'Type "/help" for command list.')
    input_method_hint()
    with console.status(f"Loading {MODEL}...", spinner="dots"):
        wait_for_server()
    last = None  # (question, history before it, command output)

    while True:
        try:
            line = read_user_input().strip()
        except KeyboardInterrupt:      # Ctrl+C while the AI is idle: quit
            print(RESET)
            break
        if line:
            console.print(block("You :", Text(line, style="bold green"), "bold green"))
        SHOWN["ai"] = False
        load_config()                 # picks up edits to the settings file

        line, paths = take_files(line)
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
        if "/system" in flags:
            prompts.show_system()
            continue
        if "/config" in flags:
            edit_config()
            continue

        try:
            attached, notes = read_files(paths)
        except ValueError as e:
            note(str(e))
            continue
        for text in notes:
            note(text)
        if attached and not question and "/regen" not in flags:
            question = "Summarize this file."

        old_output = ""
        if "/regen" in flags:
            if not last:
                print("Nothing to regenerate yet.")
                continue
            old_question, before, old_output = last
            prompts.history[:] = before                    # forget the old answer
            question = f"{old_question}\n{question}".strip()
        elif not question:
            if flags:
                print("Add a question, or use it with /regen.")
            continue
        elif last:
            old_output = last[2] if "/nocode" in flags else ""

        question += attached
        if len(prompts.history) > 21:         # forget the oldest messages now and then
            del prompts.history[prompts.KEEP:-10]

        before = list(prompts.history)
        last = (question, before, old_output)
        try:
            output = answer(question, flags, old_output)
        except urllib.error.HTTPError as e:     # usually: more text than the model can hold
            prompts.history[:] = before[:prompts.KEEP]
            note(f"llama-server refused the request (HTTP {e.code}). The text was probably too "
                 "long, so the chat memory was cleared. Try a smaller file.")
            continue
        last = (question, before, output)


if __name__ == "__main__":
    try:
        main()
    except EOFError:
        print(RESET)
    except KeyboardInterrupt:
        print(RESET)
    except OSError as e:
        print(RESET + f"\nCan't reach llama-server: {e}")
    print("Bye")
