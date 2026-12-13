import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
from models import Player
import special_jounin_exam as exam
import kage

class SpecialJouninTests(unittest.TestCase):
    def setUp(self):
        self.p = Player("Candidate", "Candidate", village="leaf", village_rank="chunin",
                        level=65, completed_missions=list(range(75)))
        self.p.learned_skills = ["Dynamic Entry"]
        self.p.signature_move = "Dynamic Entry"
        self.p.skill_proficiencies["Dynamic Entry"] = 150
        self.p.room_vnum = exam.kage_room(self.p)
        self.s = NS(player=self.p, send=Mock())

    def test_requirements(self):
        self.assertTrue(exam.eligible(self.p))
        self.p.completed_missions.pop()
        self.assertFalse(exam.eligible(self.p))
        self.p.completed_missions.append(1)
        self.p.skill_proficiencies["Dynamic Entry"] = 149
        self.assertFalse(exam.eligible(self.p))

    def test_no_direct_promotion(self):
        self.assertIn("Exam", kage.handle_promotion_request(self.p))
        self.assertEqual(self.p.village_rank, "chunin")

    def test_nine_of_ten_passes(self):
        self.assertTrue(exam.start(self.s))
        paper = self.s.special_jounin_exam["paper"]
        with patch.object(exam, "begin_combat") as begin:
            for i, question in enumerate(paper):
                exam.handle_input(self.s, question[1] if i else "incorrect")
            begin.assert_called_once_with(self.s)

    def test_eight_of_ten_fails(self):
        exam.start(self.s)
        paper = self.s.special_jounin_exam["paper"]
        with patch("storage.save_player"), patch.object(exam, "begin_combat") as begin:
            for i, question in enumerate(paper):
                exam.handle_input(self.s, question[1] if i > 1 else "incorrect")
            begin.assert_not_called()
        self.assertIsNone(self.s.special_jounin_exam)

    def test_signature_demonstration_is_candidate_specific(self):
        self.s.special_jounin_exam = dict(stage="combat", arena=-8100000,
                                         signature="Dynamic Entry", demonstrated=False)
        self.p.room_vnum = -8100000
        mob = NS(special_exam_owner="Other", room_vnum=-8100000)
        exam.record_hit(self.s,mob,"Dynamic Entry")
        self.assertFalse(self.s.special_jounin_exam["demonstrated"])
        mob.special_exam_owner = self.p.name
        exam.record_hit(self.s,mob,"Dynamic Entry")
        self.assertTrue(self.s.special_jounin_exam["demonstrated"])

    def test_reboot_returns_candidate(self):
        self.p.special_exam_return_vnum = self.p.room_vnum
        self.p.room_vnum = -8100000
        self.assertTrue(exam.restore_player(self.p))
        self.assertEqual(self.p.room_vnum, exam.kage_room(self.p))
        self.assertIsNone(self.p.special_exam_return_vnum)

if __name__ == "__main__":
    unittest.main()
