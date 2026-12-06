import unittest
from types import SimpleNamespace
from unittest.mock import patch
import infiltration_missions as stealth


class InfiltrationTests(unittest.TestCase):
    def test_checkpoint_search_stays_on_roads(self):
        rooms = {v: SimpleNamespace(exits={"east": v+1}, exit_flags={}) for v in range(1, 8)}
        rooms[7].exits["east"] = 99
        self.assertEqual(stealth.nearby(rooms, 1, {6}), [7])

    def test_mastery_improves_concealment(self):
        mob = SimpleNamespace(level=20)
        player = SimpleNamespace(level=20, skill_proficiencies={})
        low = stealth.detection_chance(player, mob)
        player.skill_proficiencies = {"Camouflage": 100, "Silent Movement": 100}
        self.assertLess(stealth.detection_chance(player, mob), low)

    def test_nonwalking_relocation_fails(self):
        player = SimpleNamespace(room_vnum=2, health=10, active_missions=[
            {"dynamic": {"mission_type": "infiltration"}, "last_room": 1}])
        with patch.object(stealth, "fail") as fail:
            stealth.tick(SimpleNamespace(player=player))
        fail.assert_called_once()

    def test_status_reveals_current_checkpoint_only(self):
        entry = {"progress": 1, "dynamic": {"target_count": 3, "checkpoints": [11, 22, 33]}}
        self.assertIn("22", stealth.next_checkpoint(entry))
        self.assertNotIn("33", stealth.next_checkpoint(entry))
