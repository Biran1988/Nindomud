"""Regression tests for starter stamina protection."""
import unittest
from types import SimpleNamespace

import jutsu_balance
from models import Player


class StarterStaminaTests(unittest.TestCase):
    def test_jutsu_cast_cost_boundary(self):
        art = {"stamina_cost": 10, "chakra_cost": 10}
        for level in (1, 9, 10, 11):
            actor = Player("Starter", "Starter", level=level)
            cost = jutsu_balance.cast_cost(actor, art, "stamina")
            if level <= 10:
                self.assertEqual(cost, 0)
                self.assertEqual(jutsu_balance.cast_cost(actor, art, "stamina", base_override=20), 0)
            else:
                self.assertGreater(cost, 0)
            self.assertGreater(jutsu_balance.cast_cost(actor, art, "chakra"), 0)

    def test_low_level_npc_still_pays(self):
        actor = SimpleNamespace(level=10, maximum_stamina=100)
        self.assertGreater(jutsu_balance.cast_cost(actor, {"stamina_cost": 10}, "stamina"), 0)


if __name__ == "__main__":
    unittest.main()
