"""Balanced PvE baseline and final-level experience regression tests."""
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import combat
import dice
import leveling
import mob_balance
import storage
from models import Player


class MobBalanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.data_patch = patch.object(storage, "DATA_DIR", self.temp.name)
        self.data_patch.start()
        self.addCleanup(self.data_patch.stop)
        self.vnum = 995501
        self.room = 995502
        self.original = combat.MOB_TEMPLATES.get(self.vnum)
        self.original_room = combat.MOBS_BY_ROOM.get(self.room)
        self.addCleanup(self.restore)
        self.template = combat.default_template(self.vnum, "a test mob")
        self.template["level"] = 50
        combat.MOB_TEMPLATES[self.vnum] = self.template

    def restore(self):
        if self.original is None:
            combat.MOB_TEMPLATES.pop(self.vnum, None)
        else:
            combat.MOB_TEMPLATES[self.vnum] = self.original
        if self.original_room is None:
            combat.MOBS_BY_ROOM.pop(self.room, None)
        else:
            combat.MOBS_BY_ROOM[self.room] = self.original_room

    def test_default_mob_hp_is_melee_first_curve(self):
        for level in (1, 15, 50, 100, 250):
            expected = 65 + 28 * level + level * level // 50 + min(900, max(0, level - 25) * 12)
            self.assertEqual(mob_balance.hp_for_level(level), expected)
            self.template["level"] = level
            self.assertEqual(combat.spawn_mob(self.vnum, self.room).max_health,
                             mob_balance.hp_for_level(level))
        self.assertEqual(mob_balance.target_damage_for_level(50),
                         48)

    def test_same_level_means_same_baseline_regardless_of_legacy_dice(self):
        first = combat.spawn_mob(self.vnum, self.room)
        self.template["hit_dice"] = "1d1+999999"
        self.template["damage_dice"] = "1d1+99999"
        second = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual((first.max_health, first.damage_dice),
                         (second.max_health, second.damage_dice))
        self.assertEqual(first.max_health, mob_balance.hp_for_level(50))
        expected = mob_balance.target_damage_for_level(50)
        actual = dice.average(first.damage_dice) + first.strength - 10
        self.assertLessEqual(abs(actual - expected), 2)

    def test_hitroll_scales_at_attack_tier_boundaries_and_is_used_by_combat(self):
        import derived_stats
        previous = 0
        for level in (1, 50, 99, 100, 200, 201, 250):
            with self.subTest(level=level):
                expected = mob_balance.hit_roll_for_level(level)
                self.assertGreaterEqual(expected, previous)
                previous = expected
                self.template["level"] = level
                mob = combat.spawn_mob(self.vnum, self.room)
                self.assertEqual(mob.hit_roll, expected)
                self.assertEqual(mob.dexterity, expected + 10)
                self.assertEqual(derived_stats.hit_roll(mob), expected)
                self.assertEqual(mob.attacks, combat.mob_attacks_at_level(level))
        self.assertEqual(mob_balance.hit_roll_for_level(100), 142)
        self.assertEqual(mob_balance.hit_roll_for_level(250), 240)

    def test_manual_hitroll_and_autobalance_off_are_respected(self):
        self.template["level"] = 250
        self.template["hit_roll"] = 280
        stronger = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual(stronger.hit_roll, 280)
        self.template["hit_roll"] = 5
        standard = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual(standard.hit_roll, mob_balance.hit_roll_for_level(250))
        self.template["auto_balance"] = False
        custom = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual((custom.hit_roll, custom.dexterity), (5, 15))

    def test_staff_hitroll_scaling_persists_and_preview_reports_value(self):
        session = SimpleNamespace(account=SimpleNamespace(staff_level="administrator"), send=Mock())
        mob_balance.cmd_mobscale(session, ["hitroll", "150"])
        self.assertEqual(mob_balance.settings()["hitroll_percent"], 150)
        self.template["level"] = 100
        mob = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual(mob.hit_roll, 213)
        mob_balance.cmd_mobscale(session, ["preview", "100"])
        self.assertIn("+213 hitroll", session.send.call_args.args[0])

    def test_mset_manual_override_respects_existing_dice(self):
        self.template.update({"auto_balance": False, "hit_dice": "1d1+39",
                              "damage_dice": "1d1+3"})
        mob = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual(mob.max_health, 40)
        self.assertEqual(mob.damage_dice, "1d1+3")

    def test_seasonal_boss_preserves_its_custom_stats(self):
        self.template.update({"_halloween_event": True, "auto_balance": False,
                              "hit_dice": "1d1+299",
                              "damage_dice": "1d1+11"})
        mob = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual((mob.max_health, mob.damage_dice), (300, "1d1+11"))

    def test_admin_can_tune_and_save_for_next_spawn(self):
        account = SimpleNamespace(staff_level="administrator")
        session = SimpleNamespace(account=account, send=Mock())
        mob_balance.cmd_mobscale(session, ["hp", "150"])
        self.assertEqual(mob_balance.settings()["hp_percent"], 150)
        self.assertTrue(os.path.isfile(os.path.join(self.temp.name, "mob_balance.json")))
        self.assertEqual(combat.spawn_mob(self.vnum, self.room).max_health,
                         mob_balance.base_hp(50) * 150 // 100)
        mob_balance.cmd_mobscale(session, ["preview", "50"])
        self.assertIn("Level 50", session.send.call_args.args[0])

    def test_regular_players_cannot_tune_mobs(self):
        session = SimpleNamespace(account=SimpleNamespace(staff_level="player"), send=Mock())
        mob_balance.cmd_mobscale(session, ["damage", "400"])
        self.assertEqual(mob_balance.settings()["damage_percent"], 100)
        self.assertIn("Only administrators", session.send.call_args.args[0])


    def test_rank_bands_cover_every_level_without_overlap(self):
        self.assertEqual(mob_balance.rank_brackets(), [
            ("student", 1, 10), ("genin", 11, 35), ("chunin", 36, 65),
            ("special jonin", 66, 200), ("jonin", 201, 250)])
        for rank, low, high in mob_balance.rank_brackets():
            for level in range(low, high + 1):
                self.assertEqual(mob_balance.rank_for_level(level), rank)

    def test_independent_settings_and_restart_migration(self):
        import json
        path = os.path.join(self.temp.name, "mob_balance.json")
        with open(path, "w") as handle:
            json.dump({"hp_percent": 120, "damage_percent": 90, "hitroll_percent": 110}, handle)
        session = SimpleNamespace(account=SimpleNamespace(staff_level="administrator"), send=Mock())
        mob_balance.cmd_mobscale(session, ["11-35", "hp", "75"])
        mob_balance.cmd_mobscale(session, ["chuunin", "damage", "140"])
        mob_balance.cmd_mobscale(session, ["special", "jounin", "hitroll", "160"])
        expected = [
            (10, 120, 90, 110), (11, 75, 90, 110), (35, 75, 90, 110),
            (36, 120, 140, 110), (65, 120, 140, 110), (66, 120, 90, 160),
            (200, 120, 90, 160), (201, 120, 90, 110),
        ]
        # Force the actual disk-load path rather than reading the cache.
        with patch.object(mob_balance, "_cached_settings", None):
            for level, hp, damage, hit in expected:
                self.assertEqual(mob_balance.settings(level),
                                 dict(hp_percent=hp, damage_percent=damage, hitroll_percent=hit))
                self.template["level"] = level
                mob = combat.spawn_mob(self.vnum, self.room)
                self.assertEqual(mob.max_health, mob_balance.base_hp(level)*hp//100)
                self.assertEqual(mob.hit_roll, mob_balance.hit_roll_for_level(level))
                self.assertEqual(mob.damage_dice, mob_balance.damage_dice_for_level(level))
        # Invalid settings must not change this bracket or any other band.
        before = mob_balance._load_settings()
        mob_balance.cmd_mobscale(session, ["genin", "hp", "5001"])
        mob_balance.cmd_mobscale(session, ["10-35", "hp", "200"])
        self.assertEqual(before, mob_balance._load_settings())
        mob_balance.cmd_mobscale(session, ["all", "damage", "125"])
        for rank, _, _ in mob_balance.rank_brackets():
            self.assertEqual(mob_balance.settings(rank=rank)["damage_percent"], 125)
        self.assertEqual(mob_balance.settings(11)["hp_percent"], 75)
        self.assertEqual(mob_balance.settings(66)["hitroll_percent"], 160)

    def test_maximum_scale_persists_and_applies_to_new_spawns(self):
        session = SimpleNamespace(account=SimpleNamespace(staff_level="administrator"), send=Mock())
        self.template["level"] = 250
        existing = combat.spawn_mob(self.vnum, self.room)
        for field in ("hp", "damage", "hitroll"):
            mob_balance.cmd_mobscale(session, ["jounin", field, "5000"])
            mob_balance.cmd_mobscale(session, ["jounin", field, "5001"])
            self.assertIn("not changed", session.send.call_args.args[0])
        with patch.object(mob_balance, "_cached_settings", None):
            self.assertEqual(mob_balance.settings(200), mob_balance.DEFAULT_SETTINGS)
            self.assertEqual(mob_balance.settings(250), dict.fromkeys(mob_balance.DEFAULT_SETTINGS, 5000))
            mob = combat.spawn_mob(self.vnum, self.room)
            self.assertEqual(mob.max_health, existing.max_health * 50)
            self.assertEqual(mob.hit_roll, existing.hit_roll * 50)
            self.assertEqual(mob.damage_dice, mob_balance.damage_dice_for_level(250))
            self.assertEqual(mob_balance.target_damage_for_level(250),
                             50 * mob_balance.target_damage_for_level(250, mob_balance.DEFAULT_SETTINGS))
        mob_balance.cmd_mobscale(session, ["all", "hp", "5000"])
        for rank, _, _ in mob_balance.rank_brackets():
            self.assertEqual(mob_balance.settings(rank=rank)["hp_percent"], 5000)

    def test_accuracy_does_not_inflate_standard_mob_armor(self):
        import derived_stats
        self.template["level"] = 250
        mob = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual(derived_stats.armor_class(mob), -90)
        mob_balance.set_percent("hitroll_percent", 200, rank="jonin")
        stronger = combat.spawn_mob(self.vnum, self.room)
        self.assertEqual(derived_stats.armor_class(stronger), -90)
        self.assertGreater(stronger.hit_roll, mob.hit_roll)
        self.template.update(auto_balance=False, hit_roll=20)
        custom = combat.spawn_mob(self.vnum, self.room)
        self.assertIsNone(custom.balanced_defense_dexterity)
        self.assertEqual(derived_stats.armor_class(custom), 10 - 2 * custom.dexterity)

    def test_hp_can_be_tuned_below_25_percent(self):
        mob_balance.set_percent("hp_percent", 1, rank="jonin")
        self.assertEqual(mob_balance.hp_for_level(250), 92)
        with self.assertRaises(ValueError):
            mob_balance.set_percent("hp_percent", 0)
        with self.assertRaises(ValueError):
            mob_balance.set_percent("damage_percent", 1)
        with self.assertRaises(ValueError):
            mob_balance.set_percent("hitroll_percent", 1)

    def test_existing_mob_unchanged_and_custom_mobs_exempt(self):
        self.template["level"] = 25
        old = combat.spawn_mob(self.vnum, self.room)
        old_health = old.max_health
        mob_balance.set_percent("hp_percent", 50, rank="genin")
        self.assertEqual(old.max_health, old_health)
        self.assertEqual(combat.spawn_mob(self.vnum, self.room).max_health, old_health//2)
        self.template.update(auto_balance=False, hit_dice="1d1+39")
        self.assertEqual(combat.spawn_mob(self.vnum, self.room).max_health, 40)


class EndgameXPTests(unittest.TestCase):
    def test_everything_through_level_225_keeps_old_pace(self):
        self.assertEqual(leveling.endgame_xp_cost_percent(224), 100)
        self.assertEqual(leveling.endgame_xp_cost_percent(225), 150)
        self.assertEqual(leveling.endgame_xp_cost_percent(249), 270)
        player = Player("XPTester", "XPTester", level=224, village_rank="elite jonin")
        player.experience = leveling.cumulative_xp_for_level(224)
        gained = leveling.credited_experience(player, leveling.xp_band_for_level(224), 250)
        self.assertEqual(gained, leveling.cumulative_xp_for_level(225))

    def test_last_25_cost_more_even_when_large_reward_crosses_boundary(self):
        player = Player("BigGain", "BigGain", level=224, village_rank="elite jonin")
        player.experience = leveling.cumulative_xp_for_level(224)
        raw = leveling.xp_band_for_level(224) + leveling.xp_band_for_level(225)
        credited = leveling.credited_experience(player, raw, 250)
        self.assertGreater(credited, leveling.cumulative_xp_for_level(225))
        self.assertLess(credited, leveling.cumulative_xp_for_level(226))

    def test_reaching_250_keeps_exact_final_floor(self):
        player = Player("FinalXP", "FinalXP", level=249, village_rank="elite jonin")
        player.experience = leveling.cumulative_xp_for_level(249)
        credited = leveling.credited_experience(player, 10**15, 250)
        self.assertEqual(credited, leveling.cumulative_xp_for_level(250))


if __name__ == "__main__":
    unittest.main()
