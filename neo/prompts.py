"""The system prompt, example messages, chat history and one-time reminders."""
import platform

from .config import config
from .console import console
from .detect import SYS_INFO, SETTINGS_APP


REMINDER_NONET = ("\n\n[Reminder: you CAN run commands here (start with a GOAL: line, end with a RUN: line if needed). "
                  "Do not use the internet this time.]")


REMINDER_NOCMD = ("\n\n[Do not run commands this time. You CAN use the internet: "
                  "start with a GOAL: line, end with a SEARCH: or OPEN: line if needed.]")


REMINDER = ("\n\n[Reminder: you CAN run commands and use the internet. "
            "If needed, start with a GOAL: line and end with a RUN:, SEARCH: or OPEN: line.]")


NOCODE = ("\n\n[Do not run commands or use the internet this time. Answer only from this "
          "conversation and what you already know. If you don't know, say so.]")


MORE = "\n\n[Answer in more detail than usual.]"
NOMD = "\n\n[Answer in plain text, without Markdown.]"


SYSTEM_BASE = f"""You are a helpful assistant on a {platform.system()} computer. Chat in plain text.
When a request needs a command or the internet, start your reply with one line:
GOAL: what the user wants in the end
Then, when you need to run a shell command, write one short sentence, then a last line like this:
RUN: the command
When you need information from the internet (news, current facts, anything you are unsure about), end with:
SEARCH: your search query
To read a web page from a search result, end with:
OPEN: the url
Searching the web is done ONLY with SEARCH:, never with RUN (there is no "search" command).
Reply in the same language the user writes in.
For greetings, thanks and general questions, do not write these lines.
You may take several steps: after you see a result, if the goal is not reached yet, write another RUN, SEARCH or OPEN line. If it is reached, just answer.
You CAN open graphical apps. Launch them with RUN, detached, like this:
RUN: setsid -f APP >/dev/null 2>&1
To open the file manager, or any folder, file or link in its default app, use xdg-open:
RUN: setsid -f xdg-open ~ >/dev/null 2>&1
To open a website, use: RUN: setsid -f xdg-open URL >/dev/null 2>&1
Never say you cannot open graphical apps, and do not ask which desktop or app the user has. Just run the command."""


DETECTED = "About this computer (already checked, do not run commands to find it out):\n" + SYS_INFO


FIND_OUT = ("If you need to know this computer's desktop, distro or shell, find out with a command first "
            "(for example: echo $XDG_CURRENT_DESKTOP), then continue.")


SYSTEM = SYSTEM_BASE + "\n" + DETECTED


history = [{"role": "system", "content": SYSTEM},
           # examples, so the model copies the format
           {"role": "user", "content": "how much memory is free?"},
           {"role": "assistant", "content": "GOAL: show how much memory is free\nI'll check the memory.\nRUN: free -h"},
           {"role": "user", "content": "what is the latest linux kernel version?"},
           {"role": "assistant", "content": "GOAL: find the latest linux kernel version\nI'll look it up.\nSEARCH: latest linux kernel version"},
           {"role": "user", "content": "open my file manager"},
           {"role": "assistant", "content": "GOAL: have the file manager window open\nOpening it.\nRUN: setsid -f xdg-open ~ >/dev/null 2>&1"}]


if SETTINGS_APP:   # an example with this desktop's real settings app
    history += [{"role": "user", "content": "open the settings"},
                {"role": "assistant",
                 "content": f"GOAL: have the settings window open\nOpening the settings.\nRUN: setsid -f {SETTINGS_APP} >/dev/null 2>&1"}]


KEEP = len(history)   # the system prompt and examples, never trimmed


def use_own_detection():
    """auto_detect is off: the AI is told nothing about this PC and must find out itself."""
    global KEEP
    history[0]["content"] = SYSTEM_BASE + "\n" + FIND_OUT
    if SETTINGS_APP:                  # drop the "open the settings" example built from the table
        del history[KEEP - 2:KEEP]
        KEEP -= 2


def show_system():
    if config["auto_detect"]:
        console.print("auto_detect is on. Neollama found this from its built-in tables "
                      "and told the AI:", style="dim", highlight=False)
        console.print(SYS_INFO or "(nothing found)", markup=False, highlight=False)
        if SETTINGS_APP:
            console.print(f'It also got an example: "open the settings" -> {SETTINGS_APP}',
                          markup=False, highlight=False)
    else:
        console.print("auto_detect is off. The AI is told nothing about this PC, so it has to "
                      "run commands to find out.", style="dim", highlight=False)


CHECK = ("Check your work. The user's goal: {goal}\n"
         "Look at what you did and what the results said. Reply with ONE line only, "
         "starting with one of these words:\n"
         "DONE (the goal is reached)\n"
         "NEXT: the one step still needed\n"
         "UNSURE: a short question about the RESULT, if you cannot tell from the output. "
         "YES must mean the goal was reached (for example: Did the file manager window open?). "
         "Never ask what the user meant.")
