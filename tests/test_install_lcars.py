import contextlib
import importlib.util
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("install_lcars", REPO / "tools" / "lcars" / "install.py")
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)

STOCK_INTRO = """\
DATA_FILE = "animation.bin"

fps, shapes, colours, frames = load(DATA_FILE)
started = None
finished = False
"""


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
        (self.badge / "startup" / "__init__.py").write_text(STOCK_INTRO)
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
        self.assertEqual(self.run_installer("--start-on-lcars", "--no-intro")[0], 0)
        self.assertIn("START_ON_LCARS = True\n", (self.menu / "__init__.py").read_text())
        self.assertTrue((self.menu / "lcars.py").is_file())
        intro = (self.badge / "startup" / "__init__.py").read_text()
        self.assertIn("SHOW_INTRO = False\n", intro)
        self.assertIn("finished = not SHOW_INTRO\n", intro)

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

    def test_intro_choices_and_unfamiliar_intros(self):
        self.run_installer("--intro")
        self.assertEqual((self.badge / "startup" / "__init__.py").read_text(), STOCK_INTRO)
        self.run_installer("--no-intro")
        self.run_installer("--intro")
        self.assertIn("SHOW_INTRO = True\n", (self.badge / "startup" / "__init__.py").read_text())

        (self.badge / "startup" / "__init__.py").write_text("custom intro")
        self.assertIn("left on", self.run_installer("--no-intro")[1])
        self.assertEqual((self.badge / "startup" / "__init__.py").read_text(), "custom intro")

    def settings(self):
        return installer.current_settings(self.badge)

    def test_nothing_is_switched_without_being_asked_for(self):
        stock = {"start_on_lcars": False, "intro": True, "expedition": True, "mona": True}
        self.run_installer()
        self.assertEqual(self.settings(), stock)
        self.assertEqual((self.badge / "startup" / "__init__.py").read_text(), STOCK_INTRO)

        with mock.patch("builtins.input", side_effect=["", "", "", "", "y"]), contextlib.redirect_stdout(io.StringIO()):
            installer.main(["--mount", str(self.badge), "--no-eject"])
        self.assertEqual(self.settings(), stock)

    def test_answers_are_applied_and_kept_by_updates(self):
        chosen = {"start_on_lcars": True, "intro": False, "expedition": True, "mona": False}
        with mock.patch("builtins.input", side_effect=["y", "y", "n", "y", "y"]), contextlib.redirect_stdout(io.StringIO()):
            installer.main(["--mount", str(self.badge), "--no-eject"])
        self.assertEqual(self.settings(), chosen)

        (self.menu / "lcars.py").write_text("older version")
        self.run_installer()
        self.assertEqual(self.settings(), chosen)
        with mock.patch("builtins.input", return_value=""), contextlib.redirect_stdout(io.StringIO()):
            installer.main(["--mount", str(self.badge), "--no-eject"])
        self.assertEqual(self.settings(), chosen)

    def test_an_earlier_version_keeps_starting_on_lcars(self):
        self.run_installer()
        launcher = self.menu / "__init__.py"
        launcher.write_text(launcher.read_text().replace("START_ON_LCARS = False", "SHOW_LCARS = True"))
        self.run_installer()
        self.assertIn("START_ON_LCARS = True\n", launcher.read_text())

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
