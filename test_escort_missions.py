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

    def test_normal_rank_request_can_randomly_issue_escort(self):
        import missions
        player = SimpleNamespace(level=25, active_missions=[], mission_cooldowns={})
        session = SimpleNamespace(player=player)
        def escort_first(options):
            options.sort(key=lambda option: option[0] != "escort")
        with patch.object(missions.random, "shuffle", side_effect=escort_first), \
                patch("escort_missions.request", return_value="Mission requested: Escort") as issue:
            result = missions.request_random_mission(session, "b")
            self.assertIn("Escort", result)
            issue.assert_called_once_with(session, "B-Rank")
            self.assertIn("dynamic_B-Rank", player.mission_cooldowns)
            self.assertIn("too recently", missions.request_random_mission(session, "b"))

    def test_unavailable_escort_falls_through_to_another_type(self):
        import missions
        player = SimpleNamespace(level=25, active_missions=[], mission_cooldowns={})
        session = SimpleNamespace(player=player)
        def escort_first(options):
            order = {"escort": 0, "delivery": 1, "hunt": 2, "recovery": 3, "infiltration": 4, "trap_clearance": 5, "trap_defense": 6}
            options.sort(key=lambda option: order[option[0]])
        with patch.object(missions.random, "shuffle", side_effect=escort_first), \
                patch("escort_missions.request", return_value="No route"), \
                patch.object(missions, "request_courier_mission", return_value="Mission requested: Courier"):
            self.assertIn("Courier", missions.request_random_mission(session, "b"))

    def test_missing_live_client_fails_after_restart(self):
        with patch("escort_missions.fail") as fail:
            escort_missions.tick(self.session)
        fail.assert_called_once()


if __name__ == "__main__":
    unittest.main()
