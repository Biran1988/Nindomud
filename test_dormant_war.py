import unittest
from unittest.mock import Mock, patch
import commands
import config
import territory


class DormantWarTests(unittest.TestCase):
    def test_no_war_activity_or_storage_access(self):
        self.assertFalse(config.TERRITORY_WAR_ENABLED)
        notify = Mock()
        with patch.object(territory, '_state', side_effect=AssertionError), patch.object(territory, '_save', side_effect=AssertionError):
            territory.ensure_war_window_scheduled(notify)
            territory.tick_income(notify)
            territory.tick_captures(notify)
            self.assertFalse(territory.war_window_active())
            self.assertEqual(territory.war_window_status(), dict(active=False, starts_at=None))
            self.assertIsNone(territory.trap_at(1))
            self.assertIsNone(territory.check_trap_trigger(Mock()))
            self.assertFalse(territory.deduct_treasury('leaf', 1))
            self.assertFalse(territory.remove_trap(1))
            for buy in (territory.buy_garrison, territory.buy_trap):
                self.assertEqual(buy('leaf', 1, 'test'), territory.DORMANT_MESSAGE)
            notify.assert_not_called()

    def test_commands_and_player_traps(self):
        for name in ('war', 'territory', 'garrison', 'trap'):
            session = Mock()
            commands.COMMANDS[name](session, ['buy', 'bomb'])
            session.send.assert_called_once_with(territory.DORMANT_MESSAGE)
        with patch('room_trap_tags.command') as place, patch('trap_missions.disarm', return_value=True) as disarm:
            commands.cmd_trap(session, ['place', 'tag'])
            commands.cmd_trap(session, ['disable'])
            place.assert_called_once_with(session, ['tag'])
            disarm.assert_called_once_with(session)

    def test_reenable(self):
        with patch.object(config, 'TERRITORY_WAR_ENABLED', True), patch.object(territory, '_state', return_value={'war_window': {'active_until': 123}}), patch('territory.time.time', return_value=100):
            self.assertTrue(territory.war_window_active())
