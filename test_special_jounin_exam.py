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

    @patch("storage.save_player")
    def test_examiner_fourfold_health_and_damage(self, save):
        import combat, data_jutsu, mob_jutsu
        from copy import deepcopy
        self.assertTrue(exam.start(self.s))
        try:
            exam.begin_combat(self.s)
            mob = next(iter(combat.mobs_in_room(self.p.room_vnum)))
            self.assertEqual((mob.health, mob.max_health), (20000, 20000))
            self.assertEqual((mob.level, mob.attacks), (100, 3))
            baseline = deepcopy(mob)
            del baseline.exam_damage_multiplier
            baseline.health = baseline.max_health = 5000
            with patch("combat.dice.roll", return_value=60):
                self.assertEqual(combat._mob_attack_damage(mob),
                                 4 * combat._mob_attack_damage(baseline))

            def cast_damage(attacker):
                self.s.combat_target = attacker
                self.p.health = self.p.maximum_health = 10000
                art = data_jutsu.JUTSU["chakra ball"]
                with patch("combat_tactics.choose_npc_jutsu", return_value=("chakra ball", art)), \
                     patch("mob_jutsu.random.randint", side_effect=[1, 1, 100]), \
                     patch("combat.roll_jutsu_damage", return_value=(10000, 0)):
                    self.assertTrue(mob_jutsu.try_cast(self.s, attacker))
                return 10000 - self.p.health

            normal = cast_damage(baseline)
            self.assertGreater(normal, 0)
            self.assertEqual(cast_damage(mob), 4 * normal)
        finally:
            exam.clear(self.s)

    def test_requirements(self):
        self.assertTrue(exam.eligible(self.p))
        self.p.completed_missions.pop()
        self.assertFalse(exam.eligible(self.p))
        self.p.completed_missions.append(1)
        self.p.skill_proficiencies["Dynamic Entry"] = 149
        self.assertFalse(exam.eligible(self.p))

    def test_chuunin_with_200_missions_and_bloodline_signature(self):
        import commands
        self.p.village_rank = "Chuunin"
        self.p.mission_completion_adjustment = 125
        name = "Eight Trigrams Sixteen Palms"
        self.p.signature_move = name
        self.p.learned_skills.append(name)
        self.p.skill_proficiencies[name] = 150
        commands.cmd_chunin_exam(self.s, ["status"])
        report = self.s.send.call_args.args[0]
        self.assertIn("200/75", report)
        self.assertNotIn("[Missing]", report)
        self.assertIsNone(exam.state_for(self.s))
        commands.cmd_chunin_exam(self.s, [])
        state = exam.state_for(self.s)
        self.assertEqual(state["stage"], "written")
        exam.handle_input(self.s, "exam status")
        self.assertEqual(state["index"], 0)
        state.update(stage="combat", arena=self.p.room_vnum, demonstrated=False)
        self.assertFalse(exam.handle_input(self.s, "perform eight trigrams sixteen palms"))
        mob = NS(special_exam_owner=self.p.name, room_vnum=self.p.room_vnum)
        exam.record_hit(self.s, mob, name)
        self.assertTrue(state["demonstrated"])

    @patch("storage.save_player")
    @patch("kage.announce_rank_up")
    def test_samurai_sabre_exam(self, announce, save):
        import combat, commands
        p, s = self.p, self.s
        p.primary_class = "bukijutsu"
        p.completed_missions = list(range(200))
        p.signature_move = "Samurai Sabre"
        p.learned_skills.append(p.signature_move)
        p.skill_proficiencies[p.signature_move] = 150
        p.equipment["wielded"] = "A Basic Sword"
        p.chakra = p.stamina = 500
        s.broadcast_room = Mock()
        commands.cmd_chunin_exam(s, [])
        state = exam.state_for(s)
        try:
            for question in state["paper"]:
                exam.handle_input(s, question[1])
            mob = next(iter(combat.mobs_in_room(p.room_vnum)))
            s.combat_target = mob
            combat._player_attack_mob_once(s, p, mob, guaranteed_hit=True)
            self.assertFalse(state["demonstrated"])
            self.assertFalse(exam.handle_input(s, "samurai sabre"))
            commands.cmd_use_jutsu(s, "samurai sabre", [])
            self.assertTrue(p.samurai_sabre_active)
            self.assertFalse(state["demonstrated"])
            mob.special_exam_decoy = True
            combat._player_attack_mob_once(s, p, mob, guaranteed_hit=True)
            self.assertFalse(state["demonstrated"])
            combat._player_attack_mob_once(s, p, mob, guaranteed_hit=True)
            self.assertTrue(state["demonstrated"])
            mob.health = 0
            self.assertTrue(exam.finish(s, mob))
            self.assertEqual(p.village_rank, "special jonin")
        finally:
            exam.clear(s)

    def test_non_attack_explains_rejection(self):
        name = "Chakra Charge"
        self.p.signature_move = name
        self.p.learned_skills.append(name)
        self.p.skill_proficiencies[name] = 150
        self.assertFalse(exam.start(self.s))
        self.assertIn("[Missing] Signature from", self.s.send.call_args.args[0])

    def test_all_class_catalog_skills_qualify(self):
        import commands
        for category in commands.JUTSU_CATALOG_CLASSES:
            self.p.primary_class = category
            for name, _ in commands._skill_catalog_for_category(category.capitalize()):
                with self.subTest(category=category, name=name):
                    self.p.learned_skills = [name]
                    self.p.signature_move = name
                    self.p.skill_proficiencies[name] = 150
                    self.assertTrue(exam.eligible(self.p))

    @patch("storage.save_player")
    @patch("kage.announce_rank_up")
    def test_class_support_signature_can_finish_without_hit(self, announce, save):
        import combat
        for category, name in [("bukijutsu", "Make Pill"), ("ninjutsu", "Hidden Mist Jutsu"),
                               ("taijutsu", "Kihon Dachi"), ("genjutsu", "Henge"),
                               ("bukijutsu", "Weapon Expert")]:
            with self.subTest(name=name):
                p, s = self.p, self.s
                p.village_rank = "chunin"
                p.signature_move = name
                p.learned_skills = [name]
                p.skill_proficiencies[name] = 150
                p.primary_class = "ninjutsu" if category != "ninjutsu" else "taijutsu"
                self.assertFalse(exam.eligible(p))
                p.primary_class = category
                self.assertTrue(exam.start(s))
                try:
                    for q in exam.state_for(s)["paper"]:
                        exam.handle_input(s, q[1])
                    mob = next(iter(combat.mobs_in_room(p.room_vnum)))
                    self.assertEqual(p.village_rank, "chunin")
                    mob.health = 0
                    self.assertTrue(exam.finish(s, mob))
                    self.assertEqual(p.village_rank, "special jonin")
                finally:
                    exam.clear(s)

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
