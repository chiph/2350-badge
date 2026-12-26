"""Host-side checks for the Brick by Brick rules."""

from pathlib import Path
import random
import sys
import unittest
from unittest.mock import Mock


APP = Path(__file__).resolve().parents[1] / "badge/apps/brick_by_brick"
sys.path.insert(0, str(APP))
try:
    import stack_rules as rules
    from stack_controls import Controls
finally:
    sys.path.pop(0)


class BrickByBrickTests(unittest.TestCase):
    def setUp(self):
        self.game = rules.Game(random.Random(42).randrange)
        self.game.start()

    def advance(self, ms, soft=False):
        for _ in range(ms // rules.STEP_MS):
            self.game.tick(soft)

    def test_bag_and_preview(self):
        expected = list(range(1, 8))
        for _ in range(3):
            seen = []
            for _ in expected:
                seen.append(self.game.piece)
                preview = self.game.next_piece
                self.game.spawn()
                self.assertEqual(self.game.piece, preview)
            self.assertEqual(sorted(seen), expected)

    def test_wall_and_floor_kicks(self):
        g = self.game
        g.piece, g.rotation, g.x = 3, 1, -1
        g.update_landing()
        self.assertTrue(g.rotate(-1))
        self.assertEqual((g.x, g.rotation), (0, 0))
        g.y = g.landing
        floor = g.y
        self.assertTrue(g.rotate(1))
        self.assertLess(g.y, floor)
        self.assertEqual(g.y, g.landing)

    def test_drop_points_and_lock_delay_reset_cap(self):
        g = self.game
        g.piece = 2
        g.update_landing()
        self.advance(50, soft=True)
        self.assertEqual(g.score, 1)
        g.y = g.landing
        for i in range(rules.MAX_RESETS):
            self.advance(rules.LOCK_MS - rules.STEP_MS)
            self.assertTrue(g.move(1 if i % 2 == 0 else -1))
        self.advance(rules.LOCK_MS - rules.STEP_MS)
        self.assertTrue(g.move(1))
        self.advance(rules.STEP_MS)
        self.assertEqual(g.board.count(2), 4)
        distance = g.landing - g.y
        g.hard_drop()
        self.assertEqual(g.score, 1 + 2 * distance)

    def test_tetris_animates_and_compacts_before_spawning(self):
        g = self.game
        g.lines = 8
        g.piece, g.rotation, g.x = 1, 1, 3
        g.board[(rules.HEIGHT - 5) * rules.COLS] = 7
        for row in range(rules.HEIGHT - 4, rules.HEIGHT):
            for col in range(rules.COLS):
                if col != 5:
                    g.board[row * rules.COLS + col] = 2
        g.update_landing()
        preview, distance = g.next_piece, g.landing - g.y
        g.hard_drop()
        self.assertEqual((g.piece, g.lines, g.level, g.score), (0, 12, 2, 800 + 2 * distance))
        self.advance(rules.CLEAR_MS - rules.STEP_MS)
        self.assertEqual(g.board.count(2), 36)
        self.advance(rules.STEP_MS)
        self.assertEqual(g.piece, preview)
        self.assertEqual(sum(g.board), 7)
        self.assertEqual(g.board[-rules.COLS], 7)

    def test_blocked_spawn_and_restart(self):
        g = self.game
        g.next_piece = 1
        g.board[rules.HIDDEN * rules.COLS + 4] = 5
        g.spawn()
        self.assertEqual((g.state, g.piece), (rules.OVER, 0))
        g.start()
        self.assertEqual((g.state, sum(g.board), g.score), (rules.PLAY, 0, 0))

    def test_physical_and_touch_directions_stay_separate(self):
        g = self.game
        g.piece = 3
        g.update_landing()
        badge = Mock()
        badge.pressed.return_value = False
        badge.pad.pressed.return_value = False
        badge.buttons.held.side_effect = lambda action: action == "down"
        controls = Controls(badge, "up", "down", "left", "right", "select", "menu", "back")
        controls.poll(g, 10)
        self.assertEqual((g.x, g.rotation), (2, 0))
        controls.poll(g, 150)
        self.assertEqual(g.x, 2)
        controls.poll(g, 10)
        self.assertEqual(g.x, 1)
        badge.buttons.held.return_value = False
        badge.buttons.held.side_effect = None
        badge.pad.pressed.side_effect = lambda action: action == "up"
        controls.poll(g, 10)
        self.assertEqual((g.x, g.rotation), (1, 1))

    def test_horizontal_repeat_is_consistent_across_frame_rates(self):
        move_counts = []
        for frame_ms in (10, 40):
            badge = Mock()
            badge.pressed.return_value = False
            badge.pad.pressed.return_value = False
            badge.buttons.held.side_effect = lambda action: action == "up"
            controls = Controls(badge, "up", "down", "left", "right", "select", "menu", "back")
            game = Mock(state=rules.PLAY)
            for _ in range(1000 // frame_ms):
                controls.poll(game, frame_ms)
            move_counts.append(game.move.call_count)

        self.assertLessEqual(abs(move_counts[0] - move_counts[1]), 1)
