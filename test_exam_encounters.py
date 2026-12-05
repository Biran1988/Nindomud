"""Regression coverage for Chuunin encounter population and scroll rules."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import chunin_exam
import exam_encounters
import combat
import forest_of_death_grid
import world

class ExamEncountersTests(unittest.TestCase):
    def test_population_density_flags_and_idempotence(self):
        rooms = forest_of_death_grid.build_rooms()
        rooms[670] = forest_of_death_grid.build_final_room()
        rooms[45].safe = True
        rooms[45].flags.append("safe")
        with patch.object(world.WORLD, "rooms", rooms), patch.object(combat, "MOB_TEMPLATES", {}), patch.object(combat, "MOBS_BY_ROOM", {}), patch.object(combat, "_respawn_queue", []), patch("chunin_exam.local_routes", return_value={}):
            exam_encounters.install()
            mobs = [m for group in combat.MOBS_BY_ROOM.values() for m in group]
            self.assertEqual(len(mobs), 313)
            self.assertFalse(rooms[45].safe)
            self.assertFalse(rooms[357].safe)
            self.assertTrue(rooms[670].safe)
            for mob in mobs:
                t = combat.MOB_TEMPLATES[mob.template_vnum]
                self.assertGreater(mob.level, chunin_exam.MIN_LEVEL)
                self.assertIn("aggressive_everyone", t["act_flags"])
                self.assertIn("Wander", t["act_flags"])
                self.assertNotIn(670, t["roadside_patrol_vnums"])
                self.assertEqual(t["mob_programs"][0]["args"], "5" if t["country_animal"] else "10")
            exam_encounters.install()
            self.assertEqual(sum(map(len, combat.MOBS_BY_ROOM.values())), 313)

    def test_confiscation_requires_both_types(self):
        h, e = chunin_exam.SCROLLS
        p = SimpleNamespace(inventory=[h, h, "A Kunai"], backpack_contents={"bag": [h]})
        self.assertFalse(chunin_exam.consume_both_scrolls(p))
        self.assertEqual(p.inventory.count(h), 2)
        p.backpack_contents["bag"].extend([e, e, "A Rope"])
        self.assertTrue(chunin_exam.consume_both_scrolls(p))
        self.assertEqual(p.inventory, ["A Kunai"])
        self.assertEqual(p.backpack_contents["bag"], ["A Rope"])
