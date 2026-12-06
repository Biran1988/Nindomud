import unittest
from types import SimpleNamespace
from unittest.mock import patch
import trap_missions as tm

class TrapMissionTests(unittest.TestCase):
    def test_three_traps_start_defense_once(self):
        e = {"dynamic": {"mission_type": "trap_defense", "checkpoints": [1]}, "expires_at": 10**12, "planted": 0, "started": False}
        s = SimpleNamespace(player=SimpleNamespace(room_vnum=1, active_missions=[e]), send=lambda x: None)
        with patch.object(tm, "spawn_wave") as spawn, patch("storage.save_player"):
            for _ in range(4):
                self.assertTrue(tm.place(s, "explosive"))
            self.assertEqual(e["planted"], 3)
            spawn.assert_called_once()
        self.assertEqual(tm.WAVES, 3)
