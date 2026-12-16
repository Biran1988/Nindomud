import unittest
from types import SimpleNamespace
from unittest.mock import patch
import combat


class PulseTests(unittest.TestCase):
    def setUp(self):
        for key, value in [('MOBS_BY_ROOM', {}), ('MOB_TEMPLATES', {88888: combat.default_template(88888)})]:
            mock = patch.object(combat, key, value)
            mock.start()
            self.addCleanup(mock.stop)
        self.mob = combat.spawn_mob(88888, 1)

    def test_idle_then_recover(self):
        with patch.object(combat, '_mob_is_being_fought', return_value=False) as busy:
            combat.tick_all_mob_effects()
            busy.assert_not_called()
            self.mob.chakra -= 1
            self.mob.stamina -= 1
            combat.tick_all_mob_effects()
            busy.assert_called_once_with(self.mob)
            self.assertEqual(self.mob.chakra, self.mob.maximum_chakra)
            self.assertEqual(self.mob.stamina, self.mob.maximum_stamina)

    def test_busy_and_effects(self):
        self.mob.active_status_effects['poisoned'] = {'duration': 2}
        self.mob.chakra -= 1
        hp = self.mob.health
        with patch.object(combat, '_mob_is_being_fought', return_value=True):
            combat.tick_all_mob_effects()
        self.assertLess(self.mob.health, hp)
        self.assertEqual(self.mob.chakra, self.mob.maximum_chakra - 1)

    def test_identity_and_focus(self):
        a, b, other = object(), object(), object()
        session = SimpleNamespace(combat_target=a, combat_enemies=[b])
        self.assertTrue(combat.is_engaged(session, a))
        self.assertTrue(combat.is_engaged(session, b))
        self.assertFalse(combat.is_engaged(session, other))
        self.assertEqual(session.combat_enemies, [b])

    def test_one_lookup_without_summon_or_with_guard(self):
        session = SimpleNamespace(player=SimpleNamespace(room_vnum=1), combat_target=None)
        for summon in (None, self.mob):
            with patch.object(combat, 'active_summon', return_value=summon) as find:
                combat.tick_summon_round(session)
                find.assert_called_once_with(session.player)

    def test_trap_upkeep_rechecks_after_dismissal(self):
        session = SimpleNamespace(player=SimpleNamespace(level=30, chakra=0), send=lambda msg: None)
        with patch.object(combat, 'active_summon', side_effect=[self.mob, None]) as find, \
                patch('data_summons.tier_by_key', return_value={'mechanic': 'trap'}), \
                patch.object(combat, 'dismiss_summon') as dismiss:
            combat.tick_summon_round(session)
            dismiss.assert_called_once_with(session.player)
            self.assertEqual(find.call_count, 2)
