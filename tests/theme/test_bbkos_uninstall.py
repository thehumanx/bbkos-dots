import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UNINSTALL = ROOT / "dotfiles/bin/.local/bin/bbkos-uninstall"


class ProtectedPackagesTest(unittest.TestCase):
    def dry_run(self, pkg):
        """Run --dry-run for an entry owned by `pkg`, with a fake pacman and a private data dir."""
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            d = Path(d)
            apps = d / "share" / "applications"
            apps.mkdir(parents=True)
            (apps / "thing.desktop").write_text("[Desktop Entry]\nName=Thing\n")
            fakebin = d / "bin"
            fakebin.mkdir()
            pacman = fakebin / "pacman"
            pacman.write_text(f"#!/bin/sh\necho {pkg}\n")
            pacman.chmod(0o755)
            env = dict(
                os.environ,
                PATH=f"{fakebin}:{os.environ['PATH']}",
                XDG_DATA_HOME=str(d / "share"),
                XDG_DATA_DIRS=str(d / "none"),
            )
            env.pop("BBKOS_UNINSTALL_PROTECTED", None)
            return subprocess.run([str(UNINSTALL), "--dry-run", "thing"], env=env, capture_output=True, text=True)

    def test_runtime_dependencies_are_refused(self):
        for pkg in ("hyprlock", "hypridle", "grim", "cliphist", "bluez", "ddcutil", "wl-clipboard", "fish", "mpv"):
            with self.subTest(pkg=pkg):
                res = self.dry_run(pkg)
                self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
                self.assertIn("refused", res.stdout)

    def test_the_original_protected_packages_are_still_refused(self):
        for pkg in ("quickshell", "hyprland", "kitty", "thunar", "vivaldi"):
            with self.subTest(pkg=pkg):
                self.assertEqual(self.dry_run(pkg).returncode, 1)

    def test_an_ordinary_package_is_planned(self):
        res = self.dry_run("gimp")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "pacman gimp")


class AppImageTest(unittest.TestCase):
    """An AppImage entry: --dry-run lists the AppImage, the entry, its icon and its data folders."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.home = Path(self.tmp.name)
        self.apps = self.home / ".local/share/applications"
        self.apps.mkdir(parents=True)
        (self.home / "Applications").mkdir()
        self.image = self.home / "Applications/notes-x64_abc.AppImage"
        self.image.write_text("")
        icons = self.home / ".local/share/icons/hicolor/512x512/apps"
        icons.mkdir(parents=True)
        (icons / "appimagekit_abc_notes.png").write_text("")
        for d in (".config/Notes", ".local/share/notes", ".cache/notes", ".local/share/notes-other", ".config/kitty"):
            (self.home / d).mkdir(parents=True)
        fakebin = self.home / "bin"
        fakebin.mkdir()
        (fakebin / "pacman").write_text("#!/bin/sh\nexit 1\n")
        (fakebin / "pacman").chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.home), PATH=f"{fakebin}:{os.environ['PATH']}",
                        XDG_DATA_DIRS=str(self.home / "none"))
        for k in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "BBKOS_UNINSTALL_PROTECTED"):
            self.env.pop(k, None)

    def tearDown(self):
        self.tmp.cleanup()

    def entry(self, wmclass="notes", name="Notes (1)", exe=None):
        (self.apps / "appimagekit_abc-notes.desktop").write_text(
            f"[Desktop Entry]\nName={name}\nExec={exe or self.image} %U\nIcon=appimagekit_abc_notes\n"
            f"StartupWMClass={wmclass}\n")

    def run_dry(self):
        return subprocess.run([str(UNINSTALL), "--dry-run", "appimagekit_abc-notes"], env=self.env,
                              capture_output=True, text=True)

    def planned(self, res):
        return {Path(line.strip()).relative_to(self.home).as_posix() for line in res.stdout.splitlines()[1:]}

    def test_appimage_entry_icon_and_data_are_planned(self):
        self.entry()
        res = self.run_dry()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.splitlines()[0], f"appimage {self.image}")
        self.assertEqual(self.planned(res), {
            "Applications/notes-x64_abc.AppImage",
            ".local/share/applications/appimagekit_abc-notes.desktop",
            ".local/share/icons/hicolor/512x512/apps/appimagekit_abc_notes.png",
            ".config/Notes", ".local/share/notes", ".cache/notes",
        })

    def test_a_name_bbkos_uses_is_never_a_data_folder(self):
        self.entry(wmclass="kitty", name="kitty")
        planned = self.planned(self.run_dry())
        self.assertNotIn(".config/kitty", planned)
        self.assertIn("Applications/notes-x64_abc.AppImage", planned)

    def test_an_appimage_outside_home_is_not_handled(self):
        self.entry(exe="/opt/notes.AppImage")
        res = self.run_dry()
        self.assertEqual(res.returncode, 1)
        self.assertIn("was not installed by pacman", res.stdout)


if __name__ == "__main__":
    unittest.main()
