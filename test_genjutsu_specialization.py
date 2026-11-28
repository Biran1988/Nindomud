"""Regression checks for the Genjutsu specialization and status stacks."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import jutsu_balance
import status_effects
import combat


class GenjutsuSpecializationTests(unittest.TestCase):
    def setUp(self):
        self.art = {"display_name": "Test Illusion", "class_requirement": "genjutsu",
                    "damage_type": "mental", "chakra_cost": 100,
                    "tier": 1, "effect_chance_pct": 55}
        self.specialist = SimpleNamespace(primary_class="genjutsu", learned_skills=[],
                                           level=1, maximum_chakra=100, chakra_control=10)
        self.other = SimpleNamespace(**vars(self.specialist))
        self.other.primary_class = "ninjutsu"

    def test_primary_class_bonuses(self):
        self.assertEqual(jutsu_balance.effect_chance(self.specialist, self.art), 75)
        self.assertEqual(jutsu_balance.effect_chance(self.other, self.art), 55)
        self.assertEqual(jutsu_balance.effect_chance(self.specialist, self.art, 95), 100)
        base = jutsu_balance.cast_cost(self.other, self.art, "chakra")
        import math
        self.assertEqual(jutsu_balance.cast_cost(self.specialist, self.art, "chakra"),
                         math.ceil(base * .8))
        with patch("general_skills.elemental_jutsu_damage", side_effect=lambda a, j, d: d):
            self.assertEqual(jutsu_balance.boosted_damage(self.specialist, self.art, 100), 202)
            self.assertEqual(jutsu_balance.boosted_damage(self.other, self.art, 100), 155)
        base_duration = jutsu_balance.boosted_duration(self.other, self.art, 20,
                                                       effect="confused", is_pvp=True)
        self.assertEqual(jutsu_balance.boosted_duration(self.specialist, self.art, 20,
                                                        effect="confused", is_pvp=True),
                         2 * base_duration)
        for effect in ("stunned", "asleep", "paralyzed", "ringing"):
            self.assertEqual(jutsu_balance.boosted_duration(self.specialist, self.art, 20,
                                                            effect=effect, is_pvp=True), 6)

    def test_exclusions(self):
        special = dict(self.art, kkg_gate="mangekyo")
        self.assertEqual(jutsu_balance.effect_chance(self.specialist, special), 55)
        self.assertEqual(jutsu_balance.cast_cost(self.specialist, special),
                         jutsu_balance.cast_cost(self.other, special))
        self.assertEqual(jutsu_balance.cast_cost(self.specialist, self.art, base_override=222), 222)

    def test_independent_stacks_and_kai(self):
        effects = {}
        for seconds in (2, 4, 6):
            status_effects.apply_effect(effects, "confused", duration_override=seconds, genjutsu=True)
        actor = SimpleNamespace(active_status_effects=effects)
        self.assertEqual(combat._accuracy_penalty_from_effects(actor), 75)
        for _ in range(2):
            status_effects.tick_effects(effects)
        self.assertEqual(combat._accuracy_penalty_from_effects(actor), 50)
        status_effects.apply_effect(effects, "weakened", duration_override=8, genjutsu=True)
        status_effects.apply_effect(effects, "bleeding", duration_override=8)
        self.assertCountEqual(status_effects.dispel_genjutsu_effects(effects), ["confused", "weakened"])
        self.assertIn("bleeding", effects)

    def test_stack_cap_and_damage(self):
        effects = {}
        for seconds in (2, 4, 6, 8):
            status_effects.apply_effect(effects, "weakened", duration_override=seconds, genjutsu=True)
        self.assertEqual(sorted(effects["weakened"]["genjutsu_stacks"]), [4, 6, 8])
        self.assertEqual(status_effects.reduce_outgoing_damage(effects, 1000), 613)
        status_effects.apply_effect(effects, "frightened", duration_override=3, genjutsu=True)
        self.assertEqual(status_effects.reduce_outgoing_damage(effects, 1000), 490)
        for _ in range(3):
            status_effects.tick_effects(effects)
        self.assertNotIn("frightened", effects)

    def test_hard_control_and_ordinary_status_do_not_stack(self):
        effects = {}
        for name, tagged in (("asleep", True), ("confused", False)):
            for _ in range(4):
                status_effects.apply_effect(effects, name, duration_override=6, genjutsu=tagged)
            self.assertEqual(status_effects.effect_stack_count(effects[name]), 1)
            self.assertEqual(effects[name]["duration"], 6)
        self.assertEqual(status_effects.dispel_genjutsu_effects(effects), ["asleep"])
        self.assertIn("confused", effects)


if __name__ == "__main__":
    unittest.main()
