import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
from models import Player
import mission_count as m
import chunin_exam, leaderboards, force_commands, commands, config

class MissionCountTests(unittest.TestCase):
    def setUp(self):
        self.p=Player("Target","Target",village_rank="genin",level=35,completed_missions=["old","old"],mission_points=7)
        self.session=SimpleNamespace(account=SimpleNamespace(name=config.ADMIN_NAME,staff_level="implementor"),send=Mock())

    def test_set_total_preserve_history_and_rewards(self):
        with patch("immortal_practice._characters",return_value=[(self.p,True)]),patch("storage.save_player") as save:
            m.command(self.session,["target","25"])
            save.assert_called_once_with(self.p)
            self.assertEqual(m.completed_count(self.p),25)
            self.assertEqual(self.p.completed_missions,["old","old"])
            self.assertEqual(self.p.mission_points,7)
            self.assertTrue(chunin_exam.qualifies_for_exam(self.p))
            self.assertEqual(leaderboards.CATEGORIES["missions_completed"][1](self.p),25)
            self.assertEqual(m.completed_count(Player.from_dict(self.p.to_dict())),25)
            self.p.completed_missions.append("new")
            self.assertEqual(m.completed_count(self.p),26)
            m.command(self.session,["Target","0"])
            self.assertEqual(m.completed_count(self.p),0)
            self.assertEqual(len(self.p.completed_missions),3)
            self.assertFalse(chunin_exam.qualifies_for_exam(self.p))
            self.p.completed_missions.append("newer")
            self.assertEqual(m.completed_count(self.p),1)

    def test_permission_validation_and_save_rollback(self):
        with patch("immortal_practice._characters",return_value=[(self.p,False)]) as chars,patch("storage.save_player",side_effect=OSError("disk")) as save:
            self.session.account.name="Other"
            m.command(self.session,["Target","25"])
            chars.assert_not_called()
            self.session.account.name=config.ADMIN_NAME
            self.session.account.staff_level="administrator"
            m.command(self.session,["Target","25"])
            chars.assert_not_called()
            self.session.account.staff_level="implementor"
            for amount in ("-1","1.5","1000001","abc"):
                m.command(self.session,["Target",amount])
            chars.assert_not_called()
            m.command(self.session,["Target","25"])
            save.assert_called_once()
            self.assertEqual(m.completed_count(self.p),2)
        self.assertIn("cannot be forced",force_commands.validate_forced_command("setmissions Target 100",immortal=True))
        self.assertIs(commands.COMMANDS["setmissions"],m.command)
