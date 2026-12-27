"""Run with python3 test/debian.py, optionally inside the Debian CI container."""

import importlib.util
import os
import platform
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

script = Path(__file__).resolve().parents[1] / "debian-gnome.py"
spec = importlib.util.spec_from_file_location("profile", script)
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)


class ProfileTest(unittest.TestCase):
    def test_plan_is_offline(self):
        with patch.object(profile, "run", side_effect=AssertionError), patch("builtins.print"):
            profile.main(["--plan", "--grub", "--limpiar", "--sin-bloqueo"])
        self.assertFalse(profile.options([]).extras)
        self.assertFalse(profile.options([]).sin_bloqueo)
        self.assertFalse(any(p.startswith("yaru-") for p in profile.PACKAGES))
        self.assertEqual(len(set(profile.EXTENSIONS)), 6)

    def test_apt_components(self):
        targets = "\n".join(f"{suite} {component} Debian"
                            for suite in ("trixie", "trixie-security", "trixie-updates")
                            for component in ("main", "non-free-firmware"))
        extra = profile.extra_sources(targets + "\ntrixie contrib Vendor")
        self.assertEqual(extra.count("Components: contrib non-free\n"), 3)
        self.assertIn("https://deb.debian.org/debian-security\nSuites: trixie-security", extra)
        self.assertEqual(profile.extra_sources(targets + "\n" + targets.replace(
            "main", "contrib").replace("non-free-firmware", "non-free")), "")

    def test_empty_firmware_index_on_netinst(self):
        base = "http://deb.debian.org/debian/dists/trixie-updates"
        targets = f"trixie-updates main Debian {base}/main/binary-amd64/Packages"
        configured = (f"{base}/non-free-firmware/binary-amd64/Packages\n"
                      "https://example.org/dists/trixie-updates/contrib/binary-amd64/Packages")
        sources = profile.extra_sources(targets, configured)
        self.assertIn("Suites: trixie-updates\nComponents: contrib non-free\n", sources)

    def test_installer_order(self):
        events = []
        with (patch.object(profile.sys, "platform", "linux"),
              patch.object(os, "geteuid", return_value=1000, create=True),
              patch.object(platform, "machine", return_value="x86_64"),
              patch.object(platform, "freedesktop_os_release", return_value={"ID": "debian", "VERSION_ID": "13"}),
              patch.dict(os.environ, DBUS_SESSION_BUS_ADDRESS="session", XDG_CURRENT_DESKTOP="GNOME"),
              patch.object(profile.shutil, "which", return_value="/usr/bin/sudo"),
              patch.object(profile, "output", return_value="GNOME Shell 48.7"),
              patch.object(profile, "run", side_effect=lambda *cmd: events.append(cmd)),
              patch.object(profile, "packages", side_effect=lambda _: events.append("packages")),
              patch.object(profile, "desktop", side_effect=lambda *args: events.append(args)),
              patch.object(profile, "extensions", side_effect=AssertionError),
              patch("builtins.print")):
            profile.main([])
            self.assertEqual(events, [("sudo", "-v"), "packages", ("env", "BONPLAND_NO_RESTART=1", "bash", script.with_name("install.sh")),
                                      (False, None)])
            events.clear()
            profile.main(["--solo-paquetes"])
            self.assertEqual(events, [("sudo", "-v"), "packages"])

    @unittest.skipUnless(os.getenv("BONPLAND_TEST_CONTAINER") == "1", "Debian container only")
    def test_debian(self):
        from gi.repository import Gio
        self.assertEqual(os.getuid(), 0)
        with tempfile.TemporaryDirectory() as tmp:
            profile.DATA = Path(tmp)
            target = profile.DATA / "test.cfg"
            profile.new_config(target, profile.GRUB_CONFIG, ["true"])
            self.assertEqual(target.read_text(), profile.GRUB_CONFIG)
            check = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet test"; . "$1"; . "$1"; echo "$GRUB_CMDLINE_LINUX_DEFAULT"'
            self.assertEqual(profile.output("sh", "-c", check, "sh", target), "quiet test splash")

            # APT sees the container's real .sources and resolves packages without installing them.
            targets = profile.output(*profile.TARGETS)
            self.assertIn("trixie main Debian", targets)
            configured = profile.output(*profile.CONFIGURED)
            self.assertIn("/dists/trixie/main/binary-amd64/Packages", configured)
            extras = profile.extra_sources(targets, configured)
            if extras:
                profile.new_config(profile.SOURCES, extras, ["apt-get", "update"])
            profile.output("apt-get", "-s", "install", "linux-headers-amd64", "showtime",
                           *profile.PACKAGES, *profile.EXTRA_PACKAGES)
            dirs = profile.extensions()
            self.assertEqual(dirs, profile.extensions())
            shell = Gio.Settings.new("org.gnome.shell")
            shell.set_strv("enabled-extensions", ["dash2dock-lite@icedman.github.com"])
            shell.set_strv("favorite-apps", ["org.gnome.Nautilus.desktop"])
            interface = Gio.Settings.new("org.gnome.desktop.interface")
            interface.set_string("gtk-theme", "MacTahoe-Dark-solid")
            interface.set_string("font-name", "SF Pro Display 11")
            lock = Gio.Settings.new("org.gnome.desktop.screensaver")
            lock.set_boolean("lock-enabled", True)
            lock.set_uint("lock-delay", 47)
            session = Gio.Settings.new("org.gnome.desktop.session")
            session.set_uint("idle-delay", 713)
            notifications = Gio.Settings.new("org.gnome.desktop.notifications")
            notifications.set_boolean("show-in-lock-screen", True)
            key = "org.gnome.settings-daemon.plugins.media-keys"
            media = Gio.Settings.new(key)
            media.set_strv("custom-keybindings", ["/example/"])
            Gio.Settings.sync()
            profile.desktop(False)
            self.assertTrue(lock.get_boolean("lock-enabled"))
            self.assertEqual(lock.get_uint("lock-delay"), 47)
            self.assertEqual(session.get_uint("idle-delay"), 713)
            self.assertFalse(notifications.get_boolean("show-in-lock-screen"))
            self.assertEqual(shell.get_strv("enabled-extensions"), ["dash2dock-lite@icedman.github.com"])
            profile.desktop(True, dirs)
            profile.desktop(True, dirs)
            self.assertTrue(set(profile.EXTENSIONS).issubset(shell.get_strv("enabled-extensions")))
            self.assertIn("dash2dock-lite@icedman.github.com", shell.get_strv("enabled-extensions"))
            self.assertEqual(shell.get_strv("favorite-apps"), ["org.gnome.Nautilus.desktop"])
            self.assertEqual(interface.get_string("gtk-theme"), "MacTahoe-Dark-solid")
            self.assertEqual(interface.get_string("font-name"), "SF Pro Display 11")
            self.assertEqual(len(media.get_strv("custom-keybindings")), 2)
            self.assertFalse(lock.get_boolean("lock-enabled"))
            self.assertEqual(session.get_uint("idle-delay"), 0)
            self.assertFalse(notifications.get_boolean("show-in-lock-screen"))


if __name__ == "__main__":
    unittest.main()
