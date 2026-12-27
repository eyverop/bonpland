#!/usr/bin/env python3
"""Perfil de Aprendamos Linux Juntos para Debian 13 con GNOME 48."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


PACKAGES = """
ca-certificates curl python3-gi dconf-cli libglib2.0-bin libglib2.0-dev-bin
build-essential checkinstall make automake cmake autoconf git dpkg wget
exfat-fuse hfsplus ntfs-3g gdebi gdebi-core synaptic
p7zip-full p7zip-rar rar unrar ffmpeg libavcodec-extra gstreamer1.0-libav
gstreamer1.0-plugins-ugly gstreamer1.0-plugins-bad gstreamer1.0-pulseaudio vorbis-tools
fonts-freefont-ttf fonts-freefont-otf fonts-inconsolata fonts-droid-fallback
xfonts-terminus ttf-bitstream-vera fonts-cantarell fonts-liberation
fonts-oflb-asana-math fonts-mathjax ttf-mscorefonts-installer fonts-ubuntu
btop htop fastfetch flatpak gnome-software-plugin-flatpak vlc thunderbird
gnome-terminal gnome-tweaks desktop-base yaru-theme-gnome-shell yaru-theme-gtk
yaru-theme-icon yaru-theme-sound yaru-theme-unity gir1.2-gnomedesktop-3.0
libgnome-desktop-3-dev gir1.2-gtop-2.0
""".split()
FLATPAKS = ["org.dupot.easyflatpak", "com.mattjakeman.ExtensionManager",
            "com.brave.Browser", "org.onlyoffice.desktopeditors"]
REMOVE = ["evolution", "gnome-music", "gnome-tour", "gnome-sound-recorder", "totem"]
EXTENSIONS = [
    "user-theme@gnome-shell-extensions.gcampax.github.com",
    "extension-list@tu.berry",
    "clipboard-indicator@tudmotu.com",
    "Vitals@CoreCoding.com",
    "appindicatorsupport@rgcjonas.gmail.com",
    "transparent-top-bar@ftpix.com",
    "dash-to-dock@micxgx.gmail.com",
    "CoverflowAltTab@palatis.blogspot.com",
    "drive-menu@gnome-shell-extensions.gcampax.github.com",
    "ding@rastersoft.com",
]
FAVORITES = [
    "com.brave.Browser", "thunderbird", "org.gnome.Terminal",
    "org.onlyoffice.desktopeditors", "org.gnome.Nautilus", "org.gnome.Software",
    "org.gnome.TextEditor", "org.gnome.Calculator",
]
DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
BACKUP = DATA / "bonpland/debian-gnome/original.json"
SOURCES = Path("/etc/apt/sources.list.d/bonpland-trixie.sources")
GRUB = Path("/etc/default/grub.d/99-bonpland.cfg")
GRUB_CONFIG = """# Bonpland Debian 13
GRUB_TIMEOUT=1
GRUB_GFXMODE=1920x1080,auto
for option in quiet splash; do
    case " ${GRUB_CMDLINE_LINUX_DEFAULT:-} " in
        *" $option "*) ;;
        *) GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT:-} $option" ;;
    esac
done
"""
WALLPAPER = "file:///usr/share/desktop-base/moonlight-theme/wallpaper/gnome-background.xml"


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def output(*args):
    return run(*args, stdout=subprocess.PIPE).stdout.strip()


def extra_sources(targets):
    """Completa las suites de Debian sin reescribir fuentes .list ni .sources."""
    present = set()
    for line in targets.splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[2] == "Debian":
            present.add(tuple(fields[:2]))
    result = ""
    for suite in ("trixie", "trixie-updates", "trixie-security"):
        missing = [c for c in ("main", "contrib", "non-free", "non-free-firmware")
                   if (suite, c) not in present]
        if missing:
            repo = "debian-security" if suite == "trixie-security" else "debian"
            result += (f"Types: deb\nURIs: https://deb.debian.org/{repo}\nSuites: {suite}\n"
                       f"Components: {' '.join(missing)}\n"
                       "Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg\n\n")
    return result


def new_config(path, contents, refresh):
    if path.is_symlink() or path.exists():
        raise SystemExit(f"Ya existe {path}. Revísalo antes de continuar.")
    run("sudo", "install", "-D", "-m", "0644", "/dev/stdin", path, input=contents)
    try:
        run("sudo", *refresh)
    except (subprocess.CalledProcessError, KeyboardInterrupt):
        run("sudo", "rm", "--", path)
        raise


def packages(virtualbox):
    update = ["apt-get", "-o", "APT::Update::Error-Mode=any", "update"]
    run("sudo", *update)
    if not SOURCES.exists():
        targets = output("apt-get", "indextargets", "--format",
                         "$(CODENAME) $(COMPONENT) $(ORIGIN)", "Created-By: Packages")
        extra = extra_sources(targets)
        if extra:
            new_config(SOURCES, extra, update)

    headers = "linux-headers-" + os.uname().release
    if not re.search(r"^\s*Candidate: \d", output("env", "LC_ALL=C", "apt-cache",
                                                 "policy", headers), re.M):
        if virtualbox:
            raise SystemExit("Faltan las cabeceras del kernel en uso. Actualiza el kernel y reinicia.")
        print("El kernel de la ISO ya no está en APT. Se instalarán las cabeceras actuales.")
        headers = "linux-headers-amd64"
    install = ["apt-get", "install", headers, *PACKAGES]
    if virtualbox:
        install.append("dkms")
    # La variante extra de FFmpeg sustituye a libavcodec61 en Trixie.
    plan = output("env", "LC_ALL=C", *install, "-s")
    removals = set(re.findall(r"^Remv (\S+)", plan, re.M))
    if removals - {"libavcodec61", "libavcodec61:amd64"}:
        raise SystemExit(f"APT propone retirar otros paquetes. Revisa la simulación.\n{plan}")
    run("sudo", *install, "-y")
    run("sudo", "flatpak", "remote-add", "--system", "--if-not-exists", "flathub",
        "https://dl.flathub.org/repo/flathub.flatpakrepo")
    run("sudo", "flatpak", "install", "--system", "-y", "--noninteractive",
        "--or-update", "flathub", *FLATPAKS[:2])
    run("flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
        "https://dl.flathub.org/repo/flathub.flatpakrepo")
    run("flatpak", "install", "--user", "-y", "--noninteractive", "--or-update",
        "flathub", *FLATPAKS[2:])


def check_extension(folder, uuid):
    info = json.loads((folder / "metadata.json").read_text())
    if info["uuid"] != uuid or "48" not in info["shell-version"]:
        raise SystemExit(f"Extensión incompatible en {folder}. Revisa su versión para GNOME 48.")


def extensions():
    root = DATA / "gnome-shell/extensions"
    root.mkdir(parents=True, exist_ok=True)
    dirs = []
    for uuid in EXTENSIONS:
        folder = root / uuid
        system = Path("/usr/share/gnome-shell/extensions") / uuid
        if not folder.exists() and system.exists():
            folder = system
        if not folder.exists():
            print(f"Instalando {uuid}", flush=True)
            with tempfile.TemporaryDirectory(dir=root.parent) as temp:
                archive, unpacked = Path(temp) / "ext.zip", Path(temp) / uuid
                run("curl", "-fsSL", "--retry", "3", "-o", archive,
                    f"https://extensions.gnome.org/download-extension/{uuid}.shell-extension.zip?shell_version=48")
                with zipfile.ZipFile(archive) as z:
                    z.extractall(unpacked)
                check_extension(unpacked, uuid)
                if (unpacked / "schemas").is_dir():
                    run("glib-compile-schemas", unpacked / "schemas")
                unpacked.rename(folder)
        check_extension(folder, uuid)
        if (folder / "schemas/gschemas.compiled").exists():
            dirs.append(folder / "schemas")
    return dirs


def settings(unlocked):
    values = {
        "org.gnome.desktop.interface": {
            "color-scheme": "prefer-dark", "accent-color": "blue", "cursor-theme": "Yaru",
            "gtk-theme": "Yaru-blue-dark", "icon-theme": "Yaru-blue-dark",
            "font-name": "Ubuntu 11", "document-font-name": "Sans 11",
            "monospace-font-name": "Ubuntu Mono 14",
        },
        "org.gnome.desktop.background": {
            "picture-uri": WALLPAPER, "picture-uri-dark": WALLPAPER, "picture-options": "zoom",
        },
        "org.gnome.desktop.wm.preferences": {"button-layout": "appmenu:minimize,maximize,close"},
        "org.gnome.mutter": {"center-new-windows": True},
        "org.gnome.desktop.notifications": {"show-banners": False, "show-in-lock-screen": False},
        "org.gnome.system.location": {"enabled": False},
        "org.gnome.shell.extensions.user-theme": {"name": "Yaru-blue-dark"},
        "org.gnome.shell.extensions.vitals": {"update-time": 2, "position-in-panel": 1},
        "org.gnome.shell.extensions.ding": {
            "show-home": True, "show-trash": True, "start-corner": "top-left",
        },
        "org.gnome.shell.extensions.dash-to-dock": {
            "dock-position": "BOTTOM", "multi-monitor": True, "height-fraction": 0.9,
            "dash-max-icon-size": 64, "icon-size-fixed": False, "custom-theme-shrink": True,
            "intellihide": True, "dock-fixed": False, "extend-height": False,
            "click-action": "focus-minimize-or-previews", "scroll-action": "do-nothing",
            "show-trash": True, "show-mounts": True, "show-mounts-only-mounted": True,
            "show-favorites": True, "show-running": True, "show-show-apps-button": True,
            "apply-custom-theme": False, "disable-overview-on-startup": False,
        },
    }
    if unlocked:
        values["org.gnome.desktop.session"] = {"idle-delay": 0}
        values["org.gnome.desktop.screensaver"] = {"lock-enabled": False}
    return values


def desktop(schema_dirs, unlocked):
    from gi.repository import Gio, GLib

    source = Gio.SettingsSchemaSource.get_default()
    for directory in schema_dirs:
        source = Gio.SettingsSchemaSource.new_from_directory(str(directory), source, False)

    def get(name, path=None):
        schema = source.lookup(name, True)
        if schema is None:
            raise SystemExit(f"Falta el esquema de GNOME {name}")
        return Gio.Settings.new_full(schema, None, path)

    # Validar todo antes de cambiar el escritorio. Guardar solo las claves afectadas.
    pending = []
    original = json.loads(BACKUP.read_text()) if BACKUP.exists() else {}

    def queue(obj, key, value):
        schema = obj.props.settings_schema
        if not schema.has_key(key) or not obj.is_writable(key):
            raise SystemExit(f"Clave no disponible: {obj.props.path}{key}")
        spec = schema.get_key(key)
        variant = GLib.Variant(spec.get_value_type().dup_string(), value)
        if not spec.range_check(variant):
            raise SystemExit(f"Valor incompatible con {key}: {value}")
        old = obj.get_user_value(key)
        original.setdefault(obj.props.path + key, None if old is None else old.print_(True))
        pending.append((obj, key, variant))

    for schema, entries in settings(unlocked).items():
        obj = get(schema)
        for key, value in entries.items():
            queue(obj, key, value)

    media = "org.gnome.settings-daemon.plugins.media-keys"
    keys = get(media)
    paths = keys.get_strv("custom-keybindings")
    shortcut = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/bonpland-terminal/"
    for path in paths:
        item = get(media + ".custom-keybinding", path)
        binding = item.get_string("binding").lower().replace("<primary>", "<control>")
        if binding in ("<control><alt>t", "<alt><control>t"):
            if item.get_string("command") != "gnome-terminal":
                raise SystemExit("Ctrl+Alt+T ya está asignado a otro comando.")
            break
    else:
        item = get(media + ".custom-keybinding", shortcut)
        queue(item, "name", "Terminal")
        queue(item, "command", "gnome-terminal")
        queue(item, "binding", "<Control><Alt>t")
        if shortcut not in paths:
            queue(keys, "custom-keybindings", [*paths, shortcut])

    shell = get("org.gnome.shell")
    enabled = shell.get_strv("enabled-extensions")
    disabled = shell.get_strv("disabled-extensions")
    queue(shell, "favorite-apps", [name + ".desktop" for name in FAVORITES])
    queue(shell, "disabled-extensions", [x for x in disabled if x not in EXTENSIONS])
    queue(shell, "enabled-extensions", list(dict.fromkeys(enabled + EXTENSIONS)))
    queue(shell, "disable-user-extensions", False)

    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=BACKUP.parent, delete=False) as fp:
        json.dump(original, fp, indent=2)
    os.replace(fp.name, BACKUP)
    print(f"Copia de los ajustes de GNOME en {BACKUP}")
    for obj, key, value in pending:
        if not obj.set_value(key, value):
            raise SystemExit(f"No se pudo aplicar {key}. Puedes usar --restaurar.")
    Gio.Settings.sync()


def restore():
    if not BACKUP.is_file():
        raise SystemExit(f"No se encontró la copia {BACKUP}")
    for path, old in reversed(json.loads(BACKUP.read_text()).items()):
        if old is None:
            run("dconf", "reset", path)
        else:
            run("dconf", "write", path, old)
    print("Ajustes originales recuperados. Cierra la sesión y vuelve a entrar.")


def options(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true", help="mostrar los cambios sin aplicarlos")
    parser.add_argument("--solo-paquetes", action="store_true", help="omitir el perfil visual y las extensiones")
    parser.add_argument("--sin-bloqueo", action="store_true", help="desactivar el apagado de pantalla y el bloqueo automático")
    parser.add_argument("--grub", action="store_true", help="GRUB a 1 s, quiet splash y 1920×1080 con alternativa automática")
    parser.add_argument("--limpiar", action="store_true", help="pedir a APT que quite las cinco aplicaciones del video")
    parser.add_argument("--virtualbox", type=Path, metavar="CD", help="montaje del CD oficial de Guest Additions")
    parser.add_argument("--restaurar", action="store_true", help="recuperar los ajustes originales de GNOME")
    args = parser.parse_args(argv)
    if args.restaurar and len(argv) != 1:
        parser.error("Usa --restaurar por separado.")
    if args.solo_paquetes and args.sin_bloqueo:
        parser.error("--sin-bloqueo requiere el perfil de GNOME.")
    return args


def preview(args):
    print("Debian 13 amd64 · GNOME 48 · APT con main, contrib, non-free y non-free-firmware")
    print("APT y cabeceras del kernel:", *PACKAGES)
    print("Flathub del sistema:", *FLATPAKS[:2])
    print("Flathub del usuario:", *FLATPAKS[2:])
    if not args.solo_paquetes:
        print("Extensiones (incluye historial del portapapeles):", *EXTENSIONS)
        print("Ctrl+Alt+T abre GNOME Terminal. Favoritos:", *FAVORITES)
        print(json.dumps(settings(args.sin_bloqueo), indent=2))
    if args.grub:
        print(GRUB, GRUB_CONFIG)
    if args.limpiar:
        print("Retirada con confirmación de APT:", *REMOVE)
    if args.virtualbox:
        print("DKMS y Guest Additions desde", args.virtualbox)


def main(argv):
    args = options(argv)
    if args.plan:
        return preview(args)
    if sys.platform != "linux" or os.geteuid() == 0:
        raise SystemExit("Ejecuta el script como usuario normal desde Debian 13 con GNOME.")
    import platform
    release = platform.freedesktop_os_release()
    if (release["ID"], release.get("VERSION_ID"), platform.machine()) != ("debian", "13", "x86_64"):
        raise SystemExit("Se necesita Debian 13 (Trixie) amd64.")
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS") or "GNOME" not in os.getenv("XDG_CURRENT_DESKTOP", ""):
        raise SystemExit("Abre una terminal en tu sesión de GNOME.")
    if args.restaurar:
        return restore()
    if not re.search(r"\b48\b", output("gnome-shell", "--version")):
        raise SystemExit("Este perfil requiere GNOME Shell 48.")
    if not args.solo_paquetes:
        active = output("gsettings", "get", "org.gnome.shell", "enabled-extensions")
        if any(x in active for x in ("dash2dock-lite@", "ubuntu-dock@", "dash-to-panel@", "bonpland@")):
            raise SystemExit("Hay otro dock o perfil activo. Usa --solo-paquetes o restaura el escritorio anterior.")
        print("Se cambiarán los favoritos, se activará No molestar y Clipboard Indicator guardará lo que copies.")
    if args.grub and not Path("/usr/sbin/update-grub").is_file():
        raise SystemExit("Este sistema no tiene GRUB.")
    if args.virtualbox:
        cd = args.virtualbox.resolve(strict=True)
        if output("systemd-detect-virt", "--vm") != "oracle" or not cd.is_mount():
            raise SystemExit("Se requiere una máquina VirtualBox con el CD de Guest Additions montado.")
        if output("findmnt", "-n", "-o", "FSTYPE", "--target", cd) != "iso9660" or not (cd / "VBoxLinuxAdditions.run").is_file():
            raise SystemExit("No se encontró el CD de Guest Additions.")
    if not shutil.which("sudo"):
        raise SystemExit("Necesitas sudo. Consulta la preparación en DEBIAN-ES.md.")
    run("sudo", "-v")
    packages(args.virtualbox)
    if not args.solo_paquetes:
        desktop(extensions(), args.sin_bloqueo)
    if args.virtualbox:
        run("sudo", "sh", cd / "VBoxLinuxAdditions.run")
    if args.grub and not (GRUB.is_file() and GRUB.read_text() == GRUB_CONFIG):
        new_config(GRUB, GRUB_CONFIG, ["update-grub"])
    if args.limpiar:
        print("Revisa la lista completa de APT. Puede incluir metapaquetes de GNOME.", flush=True)
        run("sudo", "apt-get", "remove", *REMOVE)
    print("Listo. Reinicia cuando quieras para cargar todos los cambios.")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, subprocess.CalledProcessError, zipfile.BadZipFile, ValueError) as error:
        sys.exit(f"Instalación interrumpida. Corrige el problema y vuelve a ejecutar el script. {error}")
