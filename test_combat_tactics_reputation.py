import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import combat_tactics
import village_reputation
import commands
import status_effects

class CombatTacticsReputationTests(unittest.TestCase):
    def setUp(self):
        self.player = NS(health=100, maximum_health=100, skill_proficiencies={},
                         active_status_effects={}, chakra_nature="fire", village="leaf",
                         village_reputation={"leaf": 250}, room_vnum=5)
        self.session = NS(player=self.player, pending_cast=object(), send=Mock())
        self.mob = NS(level=30, primary_class="taijutsu")

    def test_hit_interrupts_only_pending_cast(self):
        with patch("combat_tactics.random.randint", return_value=20):
            self.assertFalse(combat_tactics.interrupt_on_hit(self.session, 5))
            self.assertTrue(combat_tactics.interrupt_on_hit(self.session, 5, "taijutsu"))
        self.assertIsNone(self.session.pending_cast)
        self.assertFalse(combat_tactics.interrupt_on_hit(self.session, 100, "taijutsu"))

    def test_mastery_and_hard_control(self):
        self.player.skill_proficiencies["Handsigns"] = 100
        with patch("combat_tactics.random.randint", return_value=15):
            self.assertFalse(combat_tactics.interrupt_on_hit(self.session, 5, "taijutsu"))
        status_effects.apply_effect(self.player.active_status_effects, "stunned")
        self.assertTrue(combat_tactics.hard_control(self.session))
        self.assertTrue(combat_tactics.cancel_cast(self.session))

    def test_npc_prefers_control_against_casting_target(self):
        attack = {"class_requirement": "taijutsu", "damage": (20, 30)}
        stun = dict(attack, effect="stunned", effect_chance_pct=100)
        self.assertGreater(combat_tactics.npc_score(self.session, self.mob, stun),
                           combat_tactics.npc_score(self.session, self.mob, attack))
        self.assertEqual(combat_tactics.choose_npc_jutsu(self.session, self.mob,
                         [("attack", attack), ("stun", stun)])[0], "stun")

    def test_reputation_benefits_and_merchant_location(self):
        self.assertEqual(village_reputation.tier(self.player), ("Honored", 15, 10))
        self.assertAlmostEqual(village_reputation.mission_multiplier(self.player), 1.15)
        with patch("areas.find_area_for_vnum", return_value=NS(name="leaf")):
            self.assertEqual(village_reputation.shop_price(self.player, 100), 90)
        with patch("areas.find_area_for_vnum", return_value=NS(name="sand")):
            self.assertEqual(village_reputation.shop_price(self.player, 100), 100)
        self.player.village_reputation["leaf"] = 500
        self.assertEqual(village_reputation.tier(self.player), ("Village Hero", 20, 15))

    def test_aff_aliases_and_stack_timers(self):
        for key in ("aff", "affects", "effects", "add"):
            self.assertIs(commands.COMMANDS[key], commands.cmd_aff)
        effects = {}
        for seconds in (20, 30):
            status_effects.apply_effect(effects, "confused", duration_override=seconds, genjutsu=True)
        display = commands._format_active_effects(effects)
        self.assertIn("2x", display)
        self.assertIn("20s, 30s", display)

if __name__ == "__main__":
    unittest.main()
