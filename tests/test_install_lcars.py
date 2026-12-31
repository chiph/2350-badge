import contextlib
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("install_lcars", REPO / "tools" / "lcars" / "install.py")
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)

class InstallLcarsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.badge = Path(folder.name).resolve()
        self.menu = self.badge / "apps" / "menu"
        shutil.copytree(REPO / "badge" / "apps" / "menu", self.menu, ignore=shutil.ignore_patterns("lcars*", "src", "photos"))
        (self.menu / "app.py").write_text("old app")
        (self.menu / "__init__.py").write_text("old launcher")
        (self.badge / "startup").mkdir()
        (self.badge / "startup" / "__init__.py").write_text("stock intro")
        # a developer's own converted font must not change the results
        no_font = mock.patch.object(installer, "MENU", self.copy_source())
        no_font.start()
        self.addCleanup(no_font.stop)
        self.original = self.snapshot()

    def copy_source(self):
        source = self.badge.parent / (self.badge.name + "-source")
        shutil.copytree(REPO / "badge" / "apps" / "menu", source, ignore=shutil.ignore_patterns("lcars.af", "photos"))
        self.addCleanup(shutil.rmtree, source)
        return source

    def snapshot(self):
        return {
            str(path.relative_to(self.badge)): path.read_bytes()
            for path in self.badge.rglob("*")
            if path.is_file() and installer.BACKUPS not in path.parts
        }

    def run_installer(self, *arguments):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            status = installer.main(["--mount", str(self.badge), "--no-eject", "--yes", *arguments])
        return status, output.getvalue()

    def test_install_then_undo_restores_every_file(self):
        self.assertEqual(self.run_installer()[0], 0)
        self.assertEqual((self.menu / "__init__.py").read_bytes(), installer.read_source(installer.MENU / "__init__.py"))
        self.assertTrue((self.menu / "lcars.py").is_file())
        for name in ("apps/menu/app.py", "startup/__init__.py"):
            self.assertEqual((self.badge / name).read_bytes(), self.original[name])

        self.assertIn("up to date", self.run_installer()[1])
        self.assertEqual(self.run_installer("--undo")[0], 0)
        self.assertEqual(self.snapshot(), self.original)

    def test_undo_after_an_update_goes_back_to_before_lcars(self):
        self.run_installer()
        (self.menu / "lcars.py").write_text("older version")
        (self.menu / "lcars.af").write_bytes(b"added later")
        self.run_installer()
        self.assertNotEqual((self.menu / "lcars.py").read_text(), "older version")
        self.run_installer("--undo")
        self.assertEqual(self.snapshot(), self.original)

    def test_a_different_launcher_version_is_refused(self):
        (self.menu / "ui.mpy").write_bytes(b"another version")
        (self.menu / "achievements.py").unlink()
        before = self.snapshot()
        status, output = self.run_installer()
        self.assertEqual(status, 1)
        self.assertIn("achievements.py, ui.mpy", output)
        self.assertEqual(self.snapshot(), before)

    def test_a_failed_copy_puts_the_old_files_back(self):
        write_file = installer.write_file

        def fail_on_launcher(path, data):
            if path == self.menu / "__init__.py" and data != b"old launcher":
                raise OSError("unplugged")
            write_file(path, data)

        with mock.patch.object(installer, "write_file", fail_on_launcher):
            self.assertEqual(self.run_installer()[0], 1)
        self.assertEqual(self.snapshot(), self.original)

    def test_dry_run_and_declining_change_nothing(self):
        self.run_installer("--dry-run")
        with mock.patch("builtins.input", return_value=""), contextlib.redirect_stdout(io.StringIO()):
            installer.main(["--mount", str(self.badge), "--no-eject"])
        self.assertEqual(self.snapshot(), self.original)
        self.assertFalse((self.badge / installer.BACKUPS).exists())

    def test_an_earlier_version_must_be_undone_first_and_undo_restores_it_all(self):
        changed = ("apps/menu/app.py", "apps/menu/__init__.py", "startup/__init__.py")
        backup = self.badge / installer.BACKUPS / "lcars-20261224-120000-000000"
        for name in changed:
            (backup / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(self.badge / name, backup / name)
        existed = {name: name in changed for name in installer.RESTORABLE}
        (backup / "manifest.json").write_text(json.dumps({"fresh": True, "existed": existed}))
        (self.menu / "app.py").write_text("SHOW_EXPEDITION = False\n")
        (self.menu / "__init__.py").write_text("SHOW_LCARS = True\n")
        (self.menu / "lcars.py").write_text("older version")
        (self.badge / "startup" / "__init__.py").write_text("SHOW_INTRO = False\n")
        before = self.snapshot()

        status, output = self.run_installer()
        self.assertEqual(status, 1)
        self.assertIn("--undo", output)
        self.assertEqual(self.snapshot(), before)

        self.assertEqual(self.run_installer("--undo")[0], 0)
        self.assertEqual(self.snapshot(), self.original)
        self.assertEqual(self.run_installer()[0], 0)

    def test_undo_without_a_backup_is_refused(self):
        status, output = self.run_installer("--undo")
        self.assertEqual(status, 1)
        self.assertIn("nothing to undo", output)
        self.assertEqual(self.snapshot(), self.original)

    def test_port_does_not_select_an_ambiguous_mounted_badge(self):
        mounted = self.badge / "mounted"
        mounted.mkdir()
        with mock.patch.object(installer, "candidate_mounts", return_value=[mounted]):
            with self.assertRaisesRegex(installer.InstallError, "Pass --mount"):
                installer.open_badge(None, "/dev/selected-badge")

    def test_port_selects_badge_when_no_volume_is_mounted(self):
        with (
            mock.patch.object(installer, "candidate_mounts", return_value=[]),
            mock.patch.object(installer.badge_serial, "mpremote_command", return_value=["mpremote"]),
            mock.patch.object(installer.badge_serial, "disk_mode", return_value=self.badge) as disk_mode,
            mock.patch.object(installer.time, "sleep"),
        ):
            self.assertEqual(installer.open_badge(None, "/dev/selected-badge"), self.badge)
        disk_mode.assert_called_once_with(["mpremote"], "/dev/selected-badge", 40)


if __name__ == "__main__":
    unittest.main()
