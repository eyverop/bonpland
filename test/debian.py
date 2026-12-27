"""Run with python3 test/debian.py, optionally inside the Debian CI container."""

import importlib.util
import os
import subprocess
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
        self.assertNotIn("org.gnome.desktop.screensaver", profile.settings(False))
        self.assertEqual(len(set(profile.EXTENSIONS)), 10)

    def test_apt_components(self):
        targets = "\n".join(f"{suite} {component} Debian"
                            for suite in ("trixie", "trixie-security", "trixie-updates")
                            for component in ("main", "non-free-firmware"))
        extra = profile.extra_sources(targets + "\ntrixie contrib Vendor")
        self.assertEqual(extra.count("Components: contrib non-free\n"), 3)
        self.assertIn("https://deb.debian.org/debian-security\nSuites: trixie-security", extra)
        self.assertEqual(profile.extra_sources(targets + "\n" + targets.replace(
            "main", "contrib").replace("non-free-firmware", "non-free")), "")

    @unittest.skipUnless(os.getenv("BONPLAND_TEST_CONTAINER") == "1", "Debian container only")
    def test_debian(self):
        from gi.repository import Gio
        self.assertEqual(os.getuid(), 0)
        with tempfile.TemporaryDirectory() as tmp:
            profile.DATA = Path(tmp)
            profile.BACKUP = profile.DATA / "saved.json"
            target = profile.DATA / "test.cfg"
            profile.new_config(target, profile.GRUB_CONFIG, ["true"])
            self.assertEqual(target.read_text(), profile.GRUB_CONFIG)
            check = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet test"; . "$1"; . "$1"; echo "$GRUB_CMDLINE_LINUX_DEFAULT"'
            self.assertEqual(profile.output("sh", "-c", check, "sh", target), "quiet test splash")

            # APT sees the container's real .sources and resolves packages without installing them.
            targets = profile.output("apt-get", "indextargets", "--format",
                                     "$(CODENAME) $(COMPONENT) $(ORIGIN)", "Created-By: Packages")
            self.assertIn("trixie main Debian", targets)
            extras = profile.extra_sources(targets)
            if extras:
                profile.new_config(profile.SOURCES, extras, ["apt-get", "update"])
            profile.output("apt-get", "-s", "install", "linux-headers-amd64", *profile.PACKAGES)
            dirs = profile.extensions()
            self.assertEqual(dirs, profile.extensions())
            shell = Gio.Settings.new("org.gnome.shell")
            shell.set_strv("enabled-extensions", ["test@example.com"])
            key = "org.gnome.settings-daemon.plugins.media-keys"
            media = Gio.Settings.new(key)
            media.set_strv("custom-keybindings", ["/example/"])
            Gio.Settings.sync()
            before = profile.output("dconf", "dump", "/")
            profile.desktop(dirs, False)
            profile.desktop(dirs, True)
            self.assertTrue(set(profile.EXTENSIONS).issubset(shell.get_strv("enabled-extensions")))
            self.assertIn("test@example.com", shell.get_strv("enabled-extensions"))
            self.assertEqual(len(media.get_strv("custom-keybindings")), 2)
            self.assertFalse(Gio.Settings.new("org.gnome.desktop.screensaver").get_boolean("lock-enabled"))
            profile.restore()
            self.assertEqual(before, profile.output("dconf", "dump", "/"))


if __name__ == "__main__":
    unittest.main()
