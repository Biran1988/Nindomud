import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import grand_jounin_exam as exam
from models import Player

class GrandJouninTests(unittest.TestCase):
    def setUp(self):
        self.p=Player("Candidate","Candidate",village="leaf",village_rank="special jonin",level=200,
                      completed_missions=list(range(750)))
        self.p.learned_skills=["Dynamic Entry","Mae Geri"]
        self.p.skill_proficiencies={"Dynamic Entry":150,"Mae Geri":100}
        self.p.signature_move="Dynamic Entry"
        self.s=NS(player=self.p,send=Mock())
    def test_requirements(self):
        self.assertTrue(exam.eligible(self.p))
        self.p.skill_proficiencies["Mae Geri"]=99
        self.assertFalse(exam.eligible(self.p))
        self.p.skill_proficiencies["Mae Geri"]=100
        self.p.completed_missions.pop()
        self.assertFalse(exam.eligible(self.p))
    def test_bank_and_puzzles(self):
        bank=exam.question_bank()
        self.assertEqual(len(bank),150)
        self.assertEqual(len({q for q,_ in bank}),150)
        self.assertEqual(len(exam.puzzles()),8)
    def test_checkpoint_and_failure(self):
        self.s.grand_jounin_exam={"stage":1,"signature":"Dynamic Entry"}
        with patch.object(exam,"cleanup"),patch("storage.save_player"):
            exam.pass_stage(self.s)
            self.assertEqual(self.p.jounin_stage,2)
            self.assertTrue(exam.fail(self.s,"test"))
            self.assertEqual(self.p.jounin_stage,0)
            self.assertGreater(self.p.jounin_retry_at,0)
    def test_reboot_only_fails_active_stage(self):
        self.p.jounin_stage=3
        self.assertFalse(exam.restore_player(self.p))
        self.assertEqual(self.p.jounin_stage,3)
        self.p.jounin_active_origin=1
        self.p.room_vnum=-9200000
        self.assertTrue(exam.restore_player(self.p))
        self.assertEqual(self.p.room_vnum,1)
        self.assertEqual(self.p.jounin_stage,0)
    def test_endurance_and_final(self):
        self.assertEqual(len(exam.ENDURANCE),6)
        self.assertEqual(exam.FINAL[2],45000)

if __name__=="__main__":
    unittest.main()
