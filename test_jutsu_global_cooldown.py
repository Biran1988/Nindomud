"""Regression coverage for the silent unlimited FIFO active-jutsu queue."""
import asyncio
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

import combat
import commands
import data_jutsu
import jutsu_global_cooldown as shared
from models import Player


class GlobalJutsuQueueTests(unittest.TestCase):
    def setUp(self):
        self.player = Player("QueueTester", "QueueTester", level=100)
        self.player.chakra = 500
        self.player.stamina = 500
        self.messages = []
        self.session = NS(player=self.player, send=self.messages.append,
                          state=NS(name="PLAYING"), pending_cast=None,
                          pending_action=None, combat_target=None, pvp_target=None,
                          account=None, broadcast_room=lambda *a, **kw: None)
        self.calls = []
        def fake_cast(session, key, words):
            self.calls.append((key, tuple(words)))
            if words == ["missing"]:
                return
            if key == "fireball jutsu" or key == "water dragon jutsu":
                combat.begin_pending_cast(session, key, None, False)
            elif session.player.cooldowns.get(key, 0) <= shared.time.time():
                session.player.chakra -= 10
                session.player.cooldowns[key] = shared.time.time() + 5
        p = patch.object(commands, "_cmd_use_jutsu_unlocked", side_effect=fake_cast)
        p.start()
        self.addCleanup(p.stop)
        self.clock = patch.object(shared.time, "time", return_value=1000.0).start()
        self.addCleanup(patch.stopall)

    def at(self, now):
        self.clock.return_value = now
        shared.process(self.session, now)

    def use(self, key, words=None):
        commands.cmd_use_jutsu(self.session, key, words or ["enemy"])

    def test_seals_only_start_after_first_cast_completion(self):
        self.use("fireball jutsu")
        first = self.session.pending_cast
        messages = list(self.messages)
        self.use("water dragon jutsu")
        self.assertIs(self.session.pending_cast, first)
        self.assertEqual(self.messages, messages)
        self.assertNotIn(shared.COOLDOWN_KEY, self.player.cooldowns)
        self.at(1008)
        self.assertEqual(len(self.calls), 1)
        self.session.pending_cast = None
        self.at(1009)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.session.pending_cast.jutsu_key, "water dragon jutsu")
        self.assertEqual(self.session.pending_cast.remaining_seconds, 3.5)
        self.assertEqual(shared.COOLDOWN_KEY in self.player.cooldowns, True)

    def test_fifo_order_and_no_resource_spend(self):
        self.use("dynamic entry")
        chakra = self.player.chakra
        self.use("mae geri")
        self.use("choku zuki")
        self.assertEqual(self.player.chakra, chakra)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.messages, [])
        self.at(1001.9)
        self.assertEqual(len(self.calls), 1)
        self.at(1002)
        self.assertEqual(self.calls[-1][0], "mae geri")
        self.assertEqual(len(self.session.queued_jutsu), 1)
        self.assertEqual(self.player.chakra, chakra - 10)
        self.at(1004)
        self.assertEqual(self.calls[-1][0], "choku zuki")
        self.assertIsNone(self.session.queued_jutsu)
        self.assertEqual(self.player.chakra, chakra - 20)

    def test_mastery_reduces_native_seals_and_physical_wait(self):
        self.player.skill_proficiencies["Fireball Jutsu"] = 100
        self.use("fireball jutsu")
        self.assertAlmostEqual(self.session.pending_cast.remaining_seconds, 2.625)
        self.session.pending_cast = None
        self.at(1004)
        self.player.skill_proficiencies[data_jutsu.JUTSU["dynamic entry"]["display_name"]] = 100
        self.use("dynamic entry")
        self.at(1005.49)
        self.assertEqual(len(self.calls), 1)
        self.at(1005.5)
        self.assertEqual(self.calls[-1][0], "dynamic entry")

    def test_individual_cooldown_waits_instead_of_dropping_head(self):
        self.use("dynamic entry")
        self.use("dynamic entry")
        self.at(1002)
        self.assertEqual(self.player.chakra, 490)
        self.assertEqual(self.player.cooldowns["dynamic entry"], 1005)
        self.assertEqual(len(self.session.queued_jutsu), 1)
        self.at(1005)
        self.assertEqual(self.player.chakra, 480)
        self.assertIsNone(self.session.queued_jutsu)

    def test_invalid_cast_does_not_set_recovery(self):
        self.use("dynamic entry", ["missing"])
        self.assertNotIn(shared.COOLDOWN_KEY, self.player.cooldowns)

    def test_room_change_cancels_queued_action(self):
        self.use("fireball jutsu")
        self.use("water dragon jutsu")
        self.player.room_vnum += 1
        self.session.pending_cast = None
        self.at(1004)
        self.assertIsNone(self.session.queued_jutsu)
        self.assertEqual(len(self.calls), 1)

    def test_aliases_share_queue(self):
        commands.dispatch_line(self.session, "dyn bandit")
        commands.dispatch_line(self.session, "perform mae geri bandit")
        commands.dispatch_line(self.session, "choku zuki bandit")
        self.at(1002)
        self.at(1004)
        self.assertEqual([key for key, _ in self.calls], ["dynamic entry", "mae geri", "choku zuki"])

    def test_unlimited_queue_keeps_every_input_and_target(self):
        self.use("fireball jutsu")
        for i in range(1000):
            self.use("water dragon jutsu", [str(i)])
        self.assertEqual(len(self.session.queued_jutsu), 1000)
        self.assertEqual([entry[1] for entry in self.session.queued_jutsu],
                         [[str(i)] for i in range(1000)])
        self.session.pending_cast = None
        self.at(1010)
        self.assertEqual(self.calls[-1], ("water dragon jutsu", ("0",)))
        self.assertEqual(len(self.session.queued_jutsu), 999)
        self.at(1020)
        self.assertEqual(len(self.calls), 2)
        self.session.pending_cast = None
        self.at(1021)
        self.assertEqual(self.calls[-1], ("water dragon jutsu", ("1",)))
        shared.clear(self.session)
        self.assertIsNone(self.session.queued_jutsu)

    def test_failed_head_does_not_discard_remaining_commands(self):
        self.use("dynamic entry")
        self.use("mae geri", ["missing"])
        self.use("choku zuki")
        self.at(1002)
        self.assertEqual(self.calls[-1], ("mae geri", ("missing",)))
        self.assertEqual(len(self.session.queued_jutsu), 1)
        self.at(1002.125)
        self.assertEqual(self.calls[-1][0], "choku zuki")
        self.assertIsNone(self.session.queued_jutsu)

    def test_dead_opponent_queue_expires_without_room_change(self):
        room = self.player.room_vnum
        old = combat.Mob(10001, 99991, "Bandit", 1, 10, 10, room, 1, 0)
        new = combat.Mob(10002, 99992, "Bandit", 1, 10, 10, room, 1, 0)
        with patch.object(combat, "mobs_in_room", return_value=[old, new]):
            self.session.combat_target = old
            self.use("dynamic entry")
            commands.cmd_use_jutsu(self.session, "mae geri", [])
            commands.cmd_use_jutsu(self.session, "choku zuki", [])
            old.health = 0
            self.session.combat_target = None
            self.at(1002)
            self.assertIsNone(self.session.queued_jutsu)
            self.assertEqual(len(self.calls), 1)
            self.use("fireball jutsu", ["Bandit"])
            self.assertEqual(self.calls[-1], ("fireball jutsu", ("Bandit",)))
            self.assertEqual(self.player.room_vnum, room)

    def test_new_input_before_pulse_does_not_inherit_dead_target(self):
        room = self.player.room_vnum
        mob = combat.Mob(10001, 99991, "Bandit", 1, 10, 10, room, 1, 0)
        with patch.object(combat, "mobs_in_room", return_value=[mob]):
            self.session.combat_target = mob
            self.use("dynamic entry")
            commands.cmd_use_jutsu(self.session, "mae geri", [])
            mob.health = 0
            self.session.combat_target = None
            self.clock.return_value = 1001
            self.use("choku zuki", ["new target"])
            self.assertEqual(len(self.session.queued_jutsu), 1)
            self.assertIsNone(self.session.queued_jutsu[0][-1])
            self.at(1002)
            self.assertEqual(self.calls[-1], ("choku zuki", ("new target",)))
            self.assertIsNone(self.session.queued_jutsu)

    def test_actual_server_pulse_resolves_cast_and_starts_next(self):
        import server
        import session as session_module
        self.session.state = session_module.State.PLAYING
        room = self.player.room_vnum
        mob = combat.Mob(10001, 99991, "Bandit", 1, 10, 10, room, 1, 0)
        self.session.combat_target = mob
        sessions = [self.session]
        with (patch.object(combat, "mobs_in_room", return_value=[mob]),
              patch.object(session_module, "ACTIVE_SESSIONS", sessions),
              patch.object(server, "ACTIVE_SESSIONS", sessions),
              patch.object(combat, "use_jutsu") as resolve,
              patch.object(combat, "grow_skill_from_usage"),
              patch.object(server.asyncio, "sleep", new=AsyncMock(side_effect=[None, asyncio.CancelledError()]))):
            self.use("fireball jutsu")
            self.session.pending_cast.target = mob
            self.session.pending_cast.last_tick_at -= 5
            self.use("water dragon jutsu")
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(server.jutsu_pulse_loop())
            resolve.assert_called_once_with(self.session, "fireball jutsu", mob)
            self.assertEqual(self.session.pending_cast.jutsu_key, "water dragon jutsu")
            self.assertIsNone(self.session.queued_jutsu)

    def test_concentration_break_preserves_remaining_casts(self):
        import combat_tactics
        self.use("fireball jutsu")
        self.use("water dragon jutsu")
        self.use("dynamic entry")
        self.assertTrue(combat_tactics.cancel_cast(self.session))
        self.assertEqual(len(self.session.queued_jutsu), 2)
        self.at(1002)
        self.assertEqual(self.session.pending_cast.jutsu_key, "water dragon jutsu")
        self.assertEqual(len(self.session.queued_jutsu), 1)

    def test_temporary_stun_pauses_without_clearing_queue(self):
        import combat_tactics, status_effects
        self.use("fireball jutsu")
        self.use("water dragon jutsu")
        status_effects.apply_effect(self.player.active_status_effects, "stunned")
        combat_tactics.cancel_cast(self.session)
        self.at(1002)
        self.assertEqual(len(self.session.queued_jutsu), 1)
        self.assertIsNone(self.session.pending_cast)
        self.player.active_status_effects.clear()
        self.at(1003)
        self.assertEqual(self.session.pending_cast.jutsu_key, "water dragon jutsu")

    def test_interrupted_opening_cast_retains_live_target(self):
        import combat_tactics
        room = self.player.room_vnum
        mob = combat.Mob(10001, 99991, "Bandit", 1, 10, 10, room, 1, 0)
        with patch.object(combat, "mobs_in_room", return_value=[mob]):
            self.use("fireball jutsu")
            self.session.pending_cast.target = mob
            self.session.pending_cast.start_combat_on_resolve = True
            commands.cmd_use_jutsu(self.session, "dynamic entry", [])
            combat_tactics.cancel_cast(self.session)
            self.at(1002)
            self.at(1004)
            self.assertEqual(self.calls[-1], ("dynamic entry", ("1.Bandit",)))

    def test_explicit_second_target_survives_first_target_death(self):
        room = self.player.room_vnum
        old = combat.Mob(10001, 99991, "Bandit", 1, 10, 10, room, 1, 0)
        new = combat.Mob(10002, 99992, "Bandit", 1, 10, 10, room, 1, 0)
        mobs = [old, new]
        with patch.object(combat, "mobs_in_room", return_value=mobs):
            self.session.combat_target = old
            self.use("dynamic entry")
            commands.cmd_use_jutsu(self.session, "mae geri", [])
            self.use("choku zuki", ["2.bandit"])
            old.health = 0
            mobs.remove(old)
            self.session.combat_target = None
            self.at(1002)
            self.assertEqual(self.calls[-1], ("choku zuki", ("1.Bandit",)))
            self.assertIsNone(self.session.queued_jutsu)

    def test_self_technique_survives_opponent_death(self):
        room = self.player.room_vnum
        mob = combat.Mob(10001, 99991, "Bandit", 1, 10, 10, room, 1, 0)
        with patch.object(combat, "mobs_in_room", return_value=[mob]):
            self.session.combat_target = mob
            self.use("dynamic entry")
            commands.cmd_use_jutsu(self.session, "barrier", [])
            mob.health = 0
            self.session.combat_target = None
            self.at(1002)
            self.assertEqual(self.calls[-1], ("barrier", ()))

    def test_ninjutsu_seal_holds_head_until_expiry(self):
        self.use("water dragon jutsu")
        self.use("fireball jutsu")
        self.session.pending_cast = None
        self.player.active_status_effects["fuinjutsu_no_ninjutsu"] = {"expires_at": 1005}
        self.at(1002)
        self.assertEqual(len(self.session.queued_jutsu), 1)
        self.assertIsNone(self.session.pending_cast)
        self.at(1005)
        self.assertEqual(self.session.pending_cast.jutsu_key, "fireball jutsu")

    def test_hand_sign_seal_does_not_block_taijutsu(self):
        self.use("dynamic entry")
        self.use("mae geri")
        self.player.active_status_effects["fuinjutsu_no_handsigns"] = {"expires_at": 1010}
        self.at(1002)
        self.assertEqual(self.calls[-1][0], "mae geri")
        self.assertIsNone(self.session.queued_jutsu)

    def test_healing_channel_holds_waiting_command(self):
        self.use("dynamic entry")
        self.use("mae geri")
        self.session.chakra_charge = {"kind": "healing"}
        self.at(1002)
        self.assertEqual(len(self.session.queued_jutsu), 1)
        self.session.chakra_charge = None
        self.at(1003)
        self.assertEqual(self.calls[-1][0], "mae geri")

    def test_passives_and_toggles_exempt(self):
        for key in ("soto uke", "hidden mist jutsu", "dual wield"):
            self.assertFalse(shared.applies(key, []))
        self.use("dynamic entry")
        self.use("soto uke")
        self.assertEqual(len(self.calls), 2)


if __name__ == "__main__":
    unittest.main()
