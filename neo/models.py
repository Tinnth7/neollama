"""The model list for the web page, and restarting llama-server with another model."""
import os, signal, socket, subprocess, time, urllib.parse, urllib.request
from pathlib import Path

from . import llm

ROOT = Path(__file__).resolve().parent.parent
MODEL_FLAGS = ("-m", "--model", "-hf", "-hfr", "--hf-repo", "-hff", "--hf-file", "-mu",
               "--model-url", "--mmproj", "-a", "--alias")
folder = ROOT
command = []          # how neollama.sh started llama-server
first_pid = 0         # that server; later ones are our own children
child = None


def setup(argv):
    global folder, command, first_pid
    for a in argv:
        if a.startswith("--modelfolder="):
            folder = Path(a.split("=", 1)[1]).expanduser()
            if not folder.is_dir():
                raise SystemExit(f"--modelfolder: no such folder: {folder}")
    command = [a for a in os.environ.get("NEO_SERVER_CMD", "").split("\n") if a]
    first_pid = int(os.environ.get("NEO_SERVER_PID") or 0)


def can_switch():
    return bool(command and first_pid)


def available():
    """{name: path} of the .gguf files in the model folder and its subfolders."""
    found = {}
    for top, dirs, files in os.walk(folder):
        if len(Path(top).relative_to(folder).parts) >= 2:
            dirs.clear()
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            low = f.lower()
            # not models of their own: vision projectors and parts 2+ of split files
            if low.endswith(".gguf") and "mmproj" not in low and (
                    "-of-" not in low or "-00001-of-" in low):
                path = Path(top) / f
                found[str(path.relative_to(folder))] = str(path)
    return dict(sorted(found.items(), key=lambda kv: kv[0].lower()))


def with_model(cmd, path):
    """The same llama-server command, but for another model."""
    out, skip = [], False
    for a in cmd:
        if skip:
            skip = False
        elif a in MODEL_FLAGS:
            skip = True
        elif a.split("=", 1)[0] not in MODEL_FLAGS:
            out.append(a)
    return out + ["-m", path]


def port_open():
    url = urllib.parse.urlsplit(llm.URL)
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex((url.hostname, url.port or 80)) == 0


def shutdown():
    """Stop the server that is running now, if it is one Neollama knows about."""
    global child, first_pid
    if child:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(15)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        child = None


def stop_server():
    global first_pid
    if child:
        shutdown()
    elif first_pid > 0:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.kill(first_pid, sig)
            except ProcessLookupError:
                break
            for _ in range(60):
                if not port_open():
                    break
                time.sleep(0.25)
            if not port_open():
                break
        first_pid = -1
    for _ in range(40):
        if not port_open():
            return
        time.sleep(0.25)
    raise OSError("the old llama-server did not stop, or another one is using the port")


def start_server(cmd):
    """Returns True once it answers. The output goes to llama.log, like neollama.sh does."""
    global child
    with open(ROOT / "llama.log", "w") as log:
        child = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT,
                                 stdin=subprocess.DEVNULL, start_new_session=True)
    for _ in range(600):
        if child.poll() is not None:
            break
        try:
            urllib.request.urlopen(llm.URL + "/health", timeout=2)
            time.sleep(0.5)
            if child.poll() is None:
                return True
        except OSError:
            time.sleep(1)
    shutdown()
    return False


def load(path):
    """Switch to the model at path. Returns "" or what went wrong."""
    global command
    old_command, new_command = command, with_model(command, path)
    stop_server()
    if start_server(new_command):
        command = new_command
        llm.MODEL = os.path.basename(path)
        return ""
    why = f"{os.path.basename(path)} did not load (too big for memory?), see llama.log."
    log = ROOT / "llama.log"
    if log.exists():
        os.replace(log, ROOT / "llama-failed.log")
        why = why.replace("llama.log", "llama-failed.log")
    return why + (" Went back to the old model." if start_server(old_command)
                  else " The old model did not come back either: restart Neollama.")
