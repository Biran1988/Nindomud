"""Regression coverage for the silent unlimited FIFO active-jutsu queue."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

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

    def test_individual_cooldown_is_not_removed(self):
        self.use("dynamic entry")
        self.use("dynamic entry")
        self.at(1002)
        self.assertEqual(self.player.chakra, 490)
        self.assertEqual(self.player.cooldowns["dynamic entry"], 1005)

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

    def test_passives_and_toggles_exempt(self):
        for key in ("soto uke", "hidden mist jutsu", "dual wield"):
            self.assertFalse(shared.applies(key, []))
        self.use("dynamic entry")
        self.use("soto uke")
        self.assertEqual(len(self.calls), 2)


if __name__ == "__main__":
    unittest.main()
