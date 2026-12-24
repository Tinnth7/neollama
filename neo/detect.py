"""Finds facts about this computer, once at startup."""
import os, platform, shutil


DESKTOPS = [  # (words in XDG_CURRENT_DESKTOP, name, settings apps in order of preference)
    (("budgie",), "Budgie", ["budgie-control-center"]),
    (("cosmic",), "COSMIC", ["cosmic-settings"]),
    (("pantheon",), "Pantheon", ["io.elementary.settings", "switchboard"]),
    (("cinnamon",), "Cinnamon", ["cinnamon-settings"]),
    (("gnome", "unity"), "GNOME", ["gnome-control-center"]),
    (("kde", "plasma"), "KDE Plasma", ["systemsettings", "systemsettings5"]),
    (("xfce",), "XFCE", ["xfce4-settings-manager"]),
    (("mate",), "MATE", ["mate-control-center"]),
    (("lxqt",), "LXQt", ["lxqt-config"]),
    (("deepin",), "Deepin", ["deepin-control-center"]),
]


WM_CONFIGS = {"niri": "~/.config/niri/config.kdl", "hypr": "~/.config/hypr/hyprland.conf",
              "sway": "~/.config/sway/config", "i3": "~/.config/i3/config",
              "river": "~/.config/river/init", "bspwm": "~/.config/bspwm/bspwmrc",
              "labwc": "~/.config/labwc/rc.xml", "openbox": "~/.config/openbox/rc.xml",
              "awesome": "~/.config/awesome/rc.lua", "qtile": "~/.config/qtile/config.py"}


SETTINGS_TOOLS = ("pavucontrol", "nm-connection-manager", "blueman-manager", "blueberry",
                  "nwg-look", "lxappearance", "wdisplays", "nwg-displays", "arandr")


PACKAGE_MANAGERS = ("pacman", "dnf", "apt", "zypper", "xbps-install", "apk", "emerge", "nix-env")


def system_info():
    """Facts about this computer, found once at startup. Returns (text, settings_app)."""
    shown = os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or ""
    raw = shown.lower()
    session = os.environ.get("XDG_SESSION_TYPE", "").lower()
    facts, settings_app = [], ""
    try:
        distro = platform.freedesktop_os_release().get("PRETTY_NAME", "")
    except (AttributeError, OSError):
        distro = ""
    if distro:
        facts.append(f"System: {distro}.")
    manager = next((m for m in PACKAGE_MANAGERS if shutil.which(m)), "")
    if manager:
        facts.append(f"Package manager: {manager}.")
    shell = os.path.basename(os.environ.get("SHELL", ""))
    if shell:
        facts.append(f"The user's shell is {shell}, but your commands run with sh, "
                     "so write plain POSIX sh syntax.")

    if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        facts.append("There is no graphical session here, so do not launch graphical apps.")
        return "\n".join(facts), settings_app

    de = next(((name, apps) for keys, name, apps in DESKTOPS if any(k in raw for k in keys)), None)
    on = f" ({session})" if session else ""
    if de:
        name, apps = de
        facts.append(f"Desktop: {name}{on}.")
        settings_app = next((a for a in apps if shutil.which(a)), "")
        if settings_app:
            facts.append(f"Its settings app is {settings_app}.")
    elif raw:
        config = next((c for k, c in WM_CONFIGS.items() if k in raw), "")
        facts.append(f"Desktop: {shown}{on}. This is a window manager, not a full desktop, "
                     "so it has no settings app."
                     + (f" Its config file is {config}." if config else ""))
    tools = [t for t in SETTINGS_TOOLS if shutil.which(t)]
    if tools:
        facts.append("Installed settings tools: " + ", ".join(tools) + ".")
    return "\n".join(facts), settings_app


SYS_INFO, SETTINGS_APP = system_info()
