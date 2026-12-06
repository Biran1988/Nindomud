"""Focused escort mission regression tests."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import escort_missions


class EscortTests(unittest.TestCase):
    def setUp(self):
        self.entry = {"mission_id": "escort-test", "progress": 0,
                      "dynamic": {"mission_type": "escort", "title": "Escort",
                                  "route": [1, 2, 3]}}
        self.player = SimpleNamespace(active_missions=[self.entry], room_vnum=1)
        self.messages = []
        self.session = SimpleNamespace(player=self.player, send=self.messages.append)

    def tearDown(self):
        escort_missions._LIVE.clear()

    def test_abandon_does_not_touch_other_missions(self):
        unrelated = {"mission_id": "hunt"}
        self.player.active_missions.append(unrelated)
        with patch("escort_missions.cleanup") as cleanup, patch("storage.save_player"):
            escort_missions.fail(self.session, "you fled combat")
        self.assertEqual(self.player.active_missions, [unrelated])
        cleanup.assert_called_once_with("escort-test")
        self.assertIn("fled", self.messages[0])

    def test_route_cannot_skip_checkpoint(self):
        with patch("escort_missions.next_step", return_value="Next direction: north."):
            self.assertFalse(escort_missions.before_walk(self.session, 3))
        self.assertTrue(escort_missions.before_walk(self.session, 2))

    def test_live_wave_blocks_walk(self):
        escort_missions._LIVE["escort-test"] = (object(), [SimpleNamespace(health=1)])
        self.assertFalse(escort_missions.before_walk(self.session, 2))

    def test_missing_live_client_fails_after_restart(self):
        with patch("escort_missions.fail") as fail:
            escort_missions.tick(self.session)
        fail.assert_called_once()


if __name__ == "__main__":
    unittest.main()
