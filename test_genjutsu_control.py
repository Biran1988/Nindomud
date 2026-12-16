import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace as NS

import combat
import commands
import data_jutsu
import genjutsu
import mob_jutsu
import status_effects as effects
import test_mob_jutsu
from models import Player


class ControlTests(unittest.TestCase):
    def setUp(self):
        factory = test_mob_jutsu.MobJutsuTests()
        self.mob = factory.make_mob(90, 'genjutsu')
        self.mob.balanced_defense_dexterity = 35
        self.session = factory.make_session(100000)
        self.player = self.session.player
        self.player.chakra = self.player.maximum_chakra = 10000
        self.player.level = 90
        self.player.primary_class = "genjutsu"
        self.session.pending_cast = None
        self.session.pvp_target = None

    def npc_hit(self, key):
        art = data_jutsu.JUTSU[key]
        with patch('mob_jutsu.available_jutsu', return_value=[(key, art)]), \
             patch('mob_jutsu.random.randint', side_effect=[1, 1, 100, 1]), \
             patch('combat.roll_jutsu_damage', return_value=(20, False)):
            self.assertTrue(mob_jutsu.try_cast(self.session, self.mob))

    def test_npc_disables_for_multiple_real_rounds(self):
        self.npc_hit("devils taunt")
        states = self.player.active_status_effects
        self.assertEqual(states["stunned"]["duration"], 24)
        for _ in range(6):
            for _ in range(3):
                effects.tick_effects(states)
            self.assertTrue(combat._is_action_blocked(self.player))
        for _ in range(6):
            effects.tick_effects(states)
        self.assertFalse(combat._is_action_blocked(self.player))

    def test_kori_stamina(self):
        self.player.stamina = 50
        self.npc_hit("kori shinchu")
        self.assertEqual(self.player.stamina, 30)
        self.assertEqual(combat._accuracy_penalty_from_effects(self.player), 15)

    def test_mob_bind_kai_and_upkeep(self):
        self.npc_hit("jubaku satsu")
        states = self.player.active_status_effects
        self.assertEqual(states["jubaku_bind"]["duration"], 90)
        before = self.mob.chakra
        with patch('combat.mobs_in_room', return_value=[self.mob]), \
             patch('status_effects.willpower_breaks', return_value=True):
            combat.tick_effects_pulse(self.session)
        self.assertEqual(self.mob.chakra, before - 2)
        self.assertTrue(combat._is_action_blocked(self.player))
        self.session.queued_jutsu = ["waiting"]
        with patch('combat._can_use_jutsu', return_value=True), patch('combat.grow_skill_from_usage'):
            commands.dispatch_line(self.session, 'north')
            self.assertEqual(self.player.room_vnum, self.mob.room_vnum)
            commands.dispatch_line(self.session, 'perform kai')
        self.assertEqual(self.session.queued_jutsu, ["waiting"])
        self.assertNotIn("jubaku_bind", states)
        genjutsu.tick_bind(self.player)
        self.assertEqual(self.mob.chakra, before - 2)

    def test_player_binds_mob_and_exhausts_chakra(self):
        room = self.player.room_vnum
        with patch.dict(combat.world.WORLD.rooms, {room: combat.world.Room(room,"Arena","Test.")}), \
             patch('combat._can_use_jutsu', return_value=True), patch('combat.grow_skill_from_usage'), \
             patch('combat.random.randint', return_value=1), patch('combat.roll_jutsu_damage', return_value=(1, False)):
            combat.use_jutsu(self.session, 'jubaku satsu', self.mob)
        self.assertTrue(combat._is_action_blocked(self.mob))
        self.assertFalse(mob_jutsu.try_cast(self.session, self.mob))
        self.player.chakra = 3
        with patch.dict(combat.MOBS_BY_ROOM, {room:[self.mob]}, clear=True):
            combat.tick_all_mob_effects([self.session])
            self.assertEqual(self.player.chakra, 1)
            combat.tick_all_mob_effects([self.session])
        self.assertFalse(combat._is_action_blocked(self.mob))

    def test_bind_expiry_and_separation(self):
        victim = Player("Other", "Other", room_vnum=self.player.room_vnum)
        for reason in ("timeout", "move", "dead", "disconnect"):
            with self.subTest(reason=reason):
                self.player.health = 100
                self.player.room_vnum = victim.room_vnum
                genjutsu.apply_attack(self.player, victim, data_jutsu.JUTSU["jubaku satsu"], "jubaku satsu", 6)
                if reason == "move":
                    self.player.room_vnum += 1
                if reason == "dead":
                    self.player.health = 0
                for _ in range(90 if reason == "timeout" else 1):
                    self.assertTrue(combat._is_action_blocked(victim))
                    genjutsu.tick_bind(victim, [] if reason == "disconnect" else [self.session])
                    effects.tick_effects(victim.active_status_effects)
                self.assertFalse(combat._is_action_blocked(victim))

    def test_pvp_bind_and_initial_resistance(self):
        room = self.player.room_vnum
        victim = Player("Other", "Other", room_vnum=room, health=100000, maximum_health=100000)
        defender = NS(player=victim, send=Mock(), pending_cast=None)
        with patch.object(combat.pvp_organizations, "check", return_value=True), \
             patch.dict(combat.world.WORLD.rooms, {room: combat.world.Room(room,"Arena","Test.",safe=False)}), \
             patch("combat._can_use_jutsu", return_value=True), patch("combat.grow_skill_from_usage"), \
             patch("combat.roll_jutsu_damage", return_value=(10, False)), \
             patch("combat._jutsu_damage_bonus", return_value=0), \
             patch("combat.random.randint", side_effect=[1,100,1]*2), \
             patch("status_effects.willpower_resists", side_effect=[True,False]):
            combat.use_jutsu_on_player(self.session, "jubaku satsu", defender)
            self.assertFalse(combat._is_action_blocked(victim))
            self.player.cooldowns.clear()
            combat.use_jutsu_on_player(self.session, "jubaku satsu", defender)
            self.assertTrue(combat._is_action_blocked(victim))
            self.assertEqual(victim.active_status_effects["jubaku_bind"]["duration"], 90)

    def test_catalog_minimums(self):
        for key, art in data_jutsu.JUTSU.items():
            if art["class_requirement"] == "genjutsu" and art.get("effect"):
                with self.subTest(key=key):
                    self.assertGreaterEqual(genjutsu.effect_duration(art, 1), 3 * art["cooldown"])
                    self.assertGreaterEqual(genjutsu.effect_duration(art, 1, 8), 3 * max(8, art["cooldown"]))

    def test_combo_and_partial_expiry(self):
        for actor in (self.mob, self.player):
            states = actor.active_status_effects
            for name in ("frightened", "weakened"):
                effects.apply_effect(states, name, duration_override=10, genjutsu=True)
            self.assertEqual(effects.reduce_outgoing_damage(states, 1000), 350)
            effects.apply_effect(states, "confused", duration_override=1, genjutsu=True)
            self.assertEqual(effects.reduce_outgoing_damage(states, 1000), 100)
            self.assertEqual(combat._accuracy_penalty_from_effects(actor), 25)
            effects.tick_effects(states)
            self.assertEqual(effects.reduce_outgoing_damage(states, 1000), 350)
            effects.dispel_genjutsu_effects(states)
            self.assertEqual(effects.reduce_outgoing_damage(states, 1000), 1000)
