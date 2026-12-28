#!/usr/bin/env python3
"""Prepara Debian 13 con GNOME 48 y aplica el estilo Mac de Bonpland."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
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
gnome-terminal
""".split()
FLATPAKS = ["org.dupot.easyflatpak",
            "com.brave.Browser", "org.onlyoffice.desktopeditors"]
WAIT = ["-o", "DPkg::Lock::Timeout=600"]
REMOVE = ["evolution", "gnome-music", "gnome-tour", "gnome-sound-recorder", "totem"]
EXTENSIONS = [
    "extension-list@tu.berry",
    "clipboard-indicator@tudmotu.com",
    "Vitals@CoreCoding.com",
    "appindicatorsupport@rgcjonas.gmail.com",
    "drive-menu@gnome-shell-extensions.gcampax.github.com",
    "ding@rastersoft.com",
]
EXTRA_PACKAGES = ["gir1.2-gnomedesktop-3.0", "libgnome-desktop-3-dev", "gir1.2-gtop-2.0"]
DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
INSTALLER = Path(__file__).resolve().with_name("install.sh")
SOURCES = Path("/etc/apt/sources.list.d/bonpland-trixie.sources")
TARGETS = ["apt-get", "indextargets", "--format", "$(CODENAME) $(COMPONENT) $(ORIGIN) $(URI)",
           "Created-By: Packages"]
CONFIGURED = ["apt-get", "indextargets", "--no-release-info", "--format", "$(URI)",
              "Created-By: Packages"]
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


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def refresh_lists(*args):
    """Al arrancar, PackageKit y las actualizaciones automáticas también usan APT, y WAIT no cubre las listas."""
    end = time.monotonic() + 600
    while True:
        done = subprocess.run(["sudo", *args], text=True, stderr=subprocess.PIPE)
        busy = re.search(r"/var/lib/apt/lists/lock", done.stderr)
        if not (done.returncode and busy and time.monotonic() < end):
            break
        print("Otro programa está usando APT. Esperando a que termine.", flush=True)
        time.sleep(5)
    print(done.stderr, end="", file=sys.stderr)
    done.check_returncode()


def output(*args):
    return run(*args, stdout=subprocess.PIPE).stdout.strip()


def extra_sources(targets, configured=""):
    """Completa las suites de Debian sin reescribir fuentes .list ni .sources."""
    present = set()
    mirrors = set()
    for line in targets.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[2] == "Debian":
            present.add(tuple(fields[:2]))
            if len(fields) == 4:
                mirrors.add(fields[3].partition("/dists/")[0])
    # Un componente vacío (p. ej. firmware en trixie-updates) puede no tener
    # índice en Release. Consultar también los objetivos configurados de APT.
    for uri in configured.splitlines():
        mirror, _, suffix = uri.partition("/dists/")
        parts = suffix.split("/")
        if mirror in mirrors and len(parts) >= 3:
            present.add((parts[0], parts[1]))
    result = ""
    for suite in ("trixie", "trixie-updates", "trixie-security"):
        missing = [c for c in ("main", "contrib", "non-free", "non-free-firmware")
                   if (suite, c) not in present]
        if missing:
            repo = "debian-security" if suite == "trixie-security" else "debian"
            # APT exige el mismo Signed-By para todas las entradas de una misma URI.
            # Si ya está en uso, emplear otro servidor oficial para el complemento.
            host = "deb.debian.org"
            if f"https://{host}/{repo}/dists/{suite}/" in targets:
                host = "security.debian.org" if suite == "trixie-security" else "ftp.debian.org"
            ring = Path("/usr/share/keyrings/debian-archive-keyring.pgp")
            if not ring.is_file():
                ring = ring.with_suffix(".gpg")
            result += (f"Types: deb\nURIs: https://{host}/{repo}\nSuites: {suite}\n"
                       f"Components: {' '.join(missing)}\n"
                       f"Signed-By: {ring}\n\n")
    return result


def new_config(path, contents, refresh):
    if path.is_symlink() or path.exists():
        raise SystemExit(f"Ya existe {path}. Revísalo antes de continuar.")
    run("sudo", "install", "-D", "-m", "0644", "/dev/stdin", path, input=contents)
    try:
        refresh_lists(*refresh)
    except (subprocess.CalledProcessError, KeyboardInterrupt):
        run("sudo", "rm", "--", path)
        raise


def packages(args):
    update = ["apt-get", "-o", "APT::Update::Error-Mode=any", "update"]
    refresh_lists(*update)
    if not SOURCES.exists():
        extra = extra_sources(output(*TARGETS), output(*CONFIGURED))
        if extra:
            new_config(SOURCES, extra, update)

    headers = "linux-headers-" + os.uname().release
    if not re.search(r"^\s*Candidate: \d", output("env", "LC_ALL=C", "apt-cache",
                                                 "policy", headers), re.M):
        if args.virtualbox:
            raise SystemExit("Faltan las cabeceras del kernel en uso. Actualiza el kernel y reinicia.")
        print("El kernel de la ISO ya no está en APT. Se instalarán las cabeceras actuales.")
        headers = "linux-headers-amd64"
    install = ["apt-get", *WAIT, "install", headers, *PACKAGES]
    if args.virtualbox:
        install.append("dkms")
    if args.extras:
        install.extend(EXTRA_PACKAGES)
    if args.limpiar:
        install.append("showtime")  # Bonpland conserva un reproductor en el dock.
    # La variante extra de FFmpeg sustituye a libavcodec61 en Trixie.
    plan = output("env", "LC_ALL=C", *install, "-s")
    removals = set(re.findall(r"^Remv (\S+)", plan, re.M))
    if removals - {"libavcodec61", "libavcodec61:amd64"}:
        raise SystemExit(f"APT propone retirar otros paquetes. Revisa la simulación.\n{plan}")
    run("sudo", *install, "-y")
    run("sudo", "flatpak", "remote-add", "--system", "--if-not-exists", "flathub",
        "https://dl.flathub.org/repo/flathub.flatpakrepo")
    run("sudo", "flatpak", "install", "--system", "-y", "--noninteractive",
        "--or-update", "flathub", *FLATPAKS[:1])
    run("flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
        "https://dl.flathub.org/repo/flathub.flatpakrepo")
    run("flatpak", "install", "--user", "-y", "--noninteractive", "--or-update",
        "flathub", *FLATPAKS[1:])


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


def terminal_shortcut():
    from gi.repository import Gio

    media = "org.gnome.settings-daemon.plugins.media-keys"
    keys = Gio.Settings.new(media)
    paths = keys.get_strv("custom-keybindings")
    shortcut = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/bonpland-terminal/"
    for path in paths:
        item = Gio.Settings.new_with_path(media + ".custom-keybinding", path)
        binding = item.get_string("binding").lower().replace("<primary>", "<control>")
        if binding in ("<control><alt>t", "<alt><control>t"):
            if item.get_string("command") != "gnome-terminal":
                print("Ctrl+Alt+T ya está asignado. Se mantiene el atajo existente.")
            return
    item = Gio.Settings.new_with_path(media + ".custom-keybinding", shortcut)
    item.set_string("name", "Terminal")
    item.set_string("command", "gnome-terminal")
    item.set_string("binding", "<Control><Alt>t")
    if shortcut not in paths:
        keys.set_strv("custom-keybindings", [*paths, shortcut])


def desktop(unlocked, schema_dirs=None):
    from gi.repository import Gio

    terminal_shortcut()
    notifications = Gio.Settings.new("org.gnome.desktop.notifications")
    notifications.set_boolean("show-banners", False)
    notifications.set_boolean("show-in-lock-screen", False)
    Gio.Settings.new("org.gnome.system.location").set_boolean("enabled", False)
    if unlocked:
        Gio.Settings.new("org.gnome.desktop.session").set_uint("idle-delay", 0)
        Gio.Settings.new("org.gnome.desktop.screensaver").set_boolean("lock-enabled", False)
    if schema_dirs is not None:
        # No sustituir los menús, el dock ni los demás ajustes de install.sh.
        shell = Gio.Settings.new("org.gnome.shell")
        enabled = shell.get_strv("enabled-extensions")
        disabled = shell.get_strv("disabled-extensions")
        source = Gio.SettingsSchemaSource.get_default()
        for directory in schema_dirs:
            source = Gio.SettingsSchemaSource.new_from_directory(str(directory), source, False)
        schema = source.lookup("org.gnome.shell.extensions.vitals", True)
        if not schema:
            raise SystemExit("Falta el esquema de Vitals.")
        Gio.Settings.new_full(schema, None, None).set_int("update-time", 2)
        shell.set_strv("disabled-extensions", [x for x in disabled if x not in EXTENSIONS])
        shell.set_strv("enabled-extensions", list(dict.fromkeys(enabled + EXTENSIONS)))
    Gio.Settings.sync()


def options(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true", help="mostrar los cambios sin aplicarlos")
    parser.add_argument("--solo-paquetes", action="store_true", help="omitir el perfil visual y las extensiones")
    parser.add_argument("--sin-bloqueo", action="store_true", help="desactivar el apagado de pantalla y el bloqueo automático")
    parser.add_argument("--grub", action="store_true", help="GRUB a 1 s, quiet splash y 1920×1080 con alternativa automática")
    parser.add_argument("--limpiar", action="store_true", help="pedir a APT que quite las cinco aplicaciones del video")
    parser.add_argument("--virtualbox", type=Path, metavar="CD", help="montaje del CD oficial de Guest Additions")
    parser.add_argument("--extras", action="store_true", help="añadir indicadores y archivos en el escritorio")
    args = parser.parse_args(argv)
    if args.solo_paquetes and (args.sin_bloqueo or args.extras):
        parser.error("--sin-bloqueo y --extras requieren el escritorio de Bonpland.")
    return args


def preview(args):
    print("Debian 13 amd64 · GNOME 48 · APT con main, contrib, non-free y non-free-firmware")
    print("APT y cabeceras del kernel:", *PACKAGES)
    print("Flathub del sistema:", *FLATPAKS[:1])
    print("Flathub del usuario:", *FLATPAKS[1:])
    if not args.solo_paquetes:
        print("Aspecto Mac y copia de seguridad mediante install.sh de Bonpland.")
        print("Ctrl+Alt+T, No molestar, sin ubicación ni notificaciones en el bloqueo.")
    if args.extras:
        print("Dependencias adicionales:", *EXTRA_PACKAGES)
        print("Extensiones:", *EXTENSIONS)
    if args.sin_bloqueo:
        print("Desactivar apagado de pantalla y bloqueo automático.")
    if args.grub:
        print(GRUB, GRUB_CONFIG)
    if args.limpiar:
        print("Instalar Showtime. Retirada con confirmación de APT:", *REMOVE)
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
    if not re.search(r"\b48\b", output("gnome-shell", "--version")):
        raise SystemExit("Este perfil requiere GNOME Shell 48.")
    if not args.solo_paquetes:
        if not INSTALLER.is_file():
            raise SystemExit("Ejecuta el script desde el repositorio de Bonpland junto a install.sh.")
        print("Bonpland aplicará el estilo Mac. Se activará No molestar.")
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
    packages(args)
    if args.virtualbox:
        run("sudo", "sh", cd / "VBoxLinuxAdditions.run")
    if args.grub and not (GRUB.is_file() and GRUB.read_text() == GRUB_CONFIG):
        new_config(GRUB, GRUB_CONFIG, ["update-grub"])
    if args.limpiar:
        print("Revisa la lista completa de APT. Puede incluir metapaquetes de GNOME.", flush=True)
        run("sudo", "apt-get", *WAIT, "remove", *REMOVE)
    if not args.solo_paquetes:
        # La copia de dconf de Bonpland debe preceder a los ajustes del tutorial.
        run("env", "BONPLAND_NO_RESTART=1", "bash", INSTALLER)
        desktop(args.sin_bloqueo, extensions() if args.extras else None)
    print("Listo. Reinicia cuando quieras para cargar todos los cambios.")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, subprocess.CalledProcessError, zipfile.BadZipFile, ValueError) as error:
        sys.exit(f"Instalación interrumpida. Corrige el problema y vuelve a ejecutar el script. {error}")
