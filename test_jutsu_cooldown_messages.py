"""Cooldown denial remains enforced without exposing a numerical timer."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

import combat
import hidden_mist
import kai
import status_effects
from models import Player


class JutsuCooldownMessageTests(unittest.TestCase):
    def setUp(self):
        self.player = Player("Caster", "Caster", level=100,
                             primary_class="taijutsu", chakra=1000, stamina=1000)
        self.messages = []
        self.session = NS(player=self.player, send=self.messages.append,
                          pending_cast=None, pending_action=None,
                          combat_target=None, pvp_target=None)
        for p in (patch.object(combat, "_can_use_jutsu", return_value=True),
                  patch.object(combat.time, "time", return_value=1000.0)):
            p.start()
            self.addCleanup(p.stop)

    def assert_denied(self, key, message):
        self.assertEqual(self.messages, [message])
        self.assertEqual(self.player.cooldowns[key], 1017.5)
        self.assertEqual((self.player.chakra, self.player.stamina), (1000, 1000))

    def test_pve_attack_keeps_cooldown_without_countdown(self):
        self.player.cooldowns["dynamic entry"] = 1017.5
        mob = combat.Mob(10001, 99991, "Bandit", 1, 10, 10, 1, 1, 0)
        combat.use_jutsu(self.session, "dynamic entry", mob)
        self.assert_denied("dynamic entry", "Dynamic Entry is still recovering.")
        self.assertEqual(mob.health, 10)

    def test_pvp_attack_keeps_cooldown_without_countdown(self):
        self.player.cooldowns["dynamic entry"] = 1017.5
        target = NS(player=Player("Rival", "Rival", level=100))
        with (patch.object(combat, "_is_linkdead", return_value=False),
              patch.object(combat.pvp_organizations, "check", return_value=True),
              patch.object(combat.world.WORLD, "get", return_value=None)):
            combat.use_jutsu_on_player(self.session, "dynamic entry", target)
        self.assert_denied("dynamic entry", "Dynamic Entry is still recovering.")

    def test_hidden_mist_keeps_cooldown_without_countdown(self):
        self.player.cooldowns[hidden_mist.JUTSU_KEY] = 1017.5
        with patch.object(hidden_mist, "owned_room", return_value=None):
            self.assertFalse(hidden_mist.cast(self.session))
        self.assert_denied(hidden_mist.JUTSU_KEY, "Hidden Mist Jutsu is still recovering.")

    def test_kai_keeps_cooldown_without_countdown(self):
        self.player.cooldowns[kai.KEY] = 1017.5
        status_effects.apply_effect(self.player.active_status_effects, "confused",
                                    source="test illusion", genjutsu=True)
        kai.cast(self.session, [])
        self.assert_denied(kai.KEY, "Kai is still recovering.")
        self.assertIn("confused", self.player.active_status_effects)

    def test_shadow_clone_keeps_cooldown_without_countdown(self):
        key = "shadow clone jutsu"
        self.player.learned_skills.append("Shadow Clone Jutsu")
        self.player.cooldowns[key] = 1017.5
        combat.use_shadow_clone_jutsu(self.session)
        self.assert_denied(key, "&WShadow Clone Jutsu&x is still recovering.")


if __name__ == "__main__":
    unittest.main()
