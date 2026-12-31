import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / "badge" / "apps" / "menu" / "lcars.py"
NOW = 1_798_000_000


class LcarsCacheTest(unittest.TestCase):
    def setUp(self):
        self.saved = {}
        state = SimpleNamespace(load=self.load_state, save=self.save_state)
        modules = {name: SimpleNamespace() for name in ("fetch", "lcars_sky", "ntptime", "wifi")}
        modules.update(
            badgeware=SimpleNamespace(State=state),
            missing_details=SimpleNamespace(missing=lambda key: False),
            secrets=SimpleNamespace(GITHUB_USERNAME="test-user", WIFI_SSID="test-network"),
            ui=SimpleNamespace(Tilt=Mock()),
        )
        spec = importlib.util.spec_from_file_location("lcars", SOURCE)
        self.lcars = importlib.util.module_from_spec(spec)
        self.lcars.color = SimpleNamespace(rgb=Mock())
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(self.lcars)
        self.lcars.badge = SimpleNamespace(ticks=100)
        self.lcars.font = SimpleNamespace(load=Mock())
        self.lcars.image = Mock()
        self.lcars.screen = SimpleNamespace(width=320, height=240)
        self.lcars.elbow = Mock()
        self.lcars.BUTTON_UP, self.lcars.BUTTON_DOWN, self.lcars.BUTTON_SELECT = "up", "down", "select"
        self.lcars.time = SimpleNamespace(time=lambda: NOW, gmtime=lambda: (2026,))

    def load_state(self, name, data):
        data.update(self.saved)

    def save_state(self, name, data):
        self.saved = data.copy()

    def test_partial_cache_keeps_missing_feed_due_after_restart(self):
        for successful in ("user", "contribs"):
            with self.subTest(successful=successful):
                self.saved = {}
                dashboard = self.lcars.Dashboard()
                if successful == "user":
                    dashboard.use_user({"followers": 0, "public_repos": 0})
                else:
                    dashboard.use_contribs({"total_contributions": 0, "weeks": []})
                reopened = self.lcars.Dashboard()
                for charging in (True, False):
                    self.assertEqual(reopened.user_feed.due(charging), successful != "user")
                    self.assertEqual(reopened.contribs_feed.due(charging), successful != "contribs")

    def test_success_does_not_refresh_older_cached_data_from_other_feed(self):
        dashboard = self.lcars.Dashboard()
        self.lcars.time.time = lambda: NOW - 3 * 3600
        dashboard.use_contribs({"total_contributions": 1, "weeks": []})
        self.lcars.time.time = lambda: NOW
        dashboard.use_user({"followers": 2, "public_repos": 3})

        reopened = self.lcars.Dashboard()
        self.assertEqual(reopened.data["github"]["contribs"], 1)
        self.assertFalse(reopened.user_feed.due(True))
        self.assertTrue(reopened.contribs_feed.due(False))

    def test_legacy_cache_is_displayable_but_both_feeds_are_due(self):
        github = {"followers": 2, "repos": 3, "contribs": 1, "weeks": [1]}
        self.saved = {"user": "test-user", "github": github, "github_at": NOW}

        reopened = self.lcars.Dashboard()
        self.assertEqual(reopened.data["github"], github)
        self.assertTrue(reopened.user_feed.due(True))
        self.assertTrue(reopened.contribs_feed.due(True))

    def test_github_label_reports_partial_feed_failure(self):
        dashboard = self.lcars.Dashboard()
        dashboard.use_user({"followers": 2, "public_repos": 3})
        dashboard.contribs_feed.fail("unavailable")

        self.assertEqual(dashboard.panel_label("github"), "OLD DATA")

    def test_github_label_reports_failure_without_cached_data(self):
        dashboard = self.lcars.Dashboard()
        dashboard.user_feed.fail("unavailable")

        self.assertEqual(dashboard.panel_label("github"), "NO DATA")

    def press(self, dashboard, *buttons):
        for button in buttons:
            self.lcars.badge.pressed = lambda asked: asked == button
            left = dashboard.handle_buttons()
        return left

    def test_start_screen_choice_is_toggled_and_survives_a_restart(self):
        dashboard = self.lcars.Dashboard()
        self.press(dashboard, "up", "up", "up")
        self.assertFalse(dashboard.confirming())
        self.press(dashboard, "select")
        self.assertTrue(self.saved["start"])
        self.assertTrue(dashboard.confirming())
        self.lcars.badge.ticks += self.lcars.CONFIRM_MS
        self.assertFalse(dashboard.confirming())

        dashboard = self.lcars.Dashboard()
        dashboard.use_user({"followers": 2, "public_repos": 3})
        self.assertTrue(self.saved["start"])
        self.press(dashboard, "up", "up", "select")
        self.assertFalse(self.saved["start"])
        self.assertIsNone(dashboard.slot)

        self.press(dashboard, "down", "select")
        self.assertEqual(dashboard.slot, 0)
        self.assertFalse(dashboard.confirming())

    def test_opening_the_app_list_turns_wifi_off_even_while_connecting(self):
        dashboard = self.lcars.Dashboard()
        self.lcars.wifi = Mock()
        self.lcars.wifi.is_connected.return_value = False

        self.assertFalse(self.press(dashboard, "none"))
        self.lcars.wifi.disconnect.assert_not_called()

        self.assertTrue(self.press(dashboard, "select"))
        self.lcars.wifi.disconnect.assert_called_once_with()
