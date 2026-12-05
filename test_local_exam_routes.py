import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import village_world_payload as payload
import local_exam_migration as migration
import chunin_exam as exam
import genin_exam
import combat

class LocalExamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        w = payload.load()['world']
        cls.state, cls.templates, cls.points = migration.plan(w['world_state'], w['templates'], w['spawn_points'], w)
        cls.routes = cls.state['country_expansion_v1']['village_clones']

    def test_all_routes_have_rooms_proctor_and_scroll_sources(self):
        rooms=self.state['rooms']; points=self.points['points']
        self.assertEqual(len(self.routes),12)
        self.assertEqual(len({r['arena'] for r in self.routes.values()}),12)
        with patch('chunin_exam.local_routes', return_value=self.routes):
            for key,r in self.routes.items():
                p=NS(village=key,room_vnum=r['start'],in_chunin_exam=False)
                self.assertEqual(exam.entrance_for(p),r['entrance'])
                self.assertEqual(exam.tower_for(p),r['tower'])
                self.assertEqual(exam.arena_for(p),r['arena'])
                self.assertTrue(all(str(v) in rooms for v in r['exam_rooms']))
                self.assertFalse(rooms[str(r['arena'])]['exits'])
                for guardian,off in [(6900,1),(6901,3)]:
                    self.assertIn(f"mob:{guardian}:{r['entrance']+off}",points)
                instructor=r['mob_map']['11']; classroom=r['start']+29
                self.assertIn(f'mob:{instructor}:{classroom}',points)
                p.room_vnum=classroom
                correct=NS(template_vnum=instructor,health=10)
                with patch.object(combat,'mobs_in_room',return_value=[NS(template_vnum=11,health=10),correct]):
                    self.assertIs(genin_exam.iruka_here(NS(player=p)),correct)
                p.in_chunin_exam=True;p.room_vnum=357
                self.assertEqual(exam.arena_for(p),670)

    def test_island_reciprocal_country_and_existing_harbor(self):
        rooms=self.state['rooms'];self.assertEqual(rooms['80009']['exits']['south'],36001)
        self.assertEqual(rooms['36001']['exits']['north'],80009)
        self.assertEqual(rooms['36025']['name'],'Whirlpool Harbor')
        self.assertEqual(rooms['80001']['name'],'Uzushio Sealing Hall')

    def test_plan_repeat_does_not_duplicate(self):
        w=payload.load()['world']
        state,custom,points=migration.plan(self.state,self.templates,self.points,w)
        self.assertEqual(state,self.state);self.assertEqual(custom,self.templates);self.assertEqual(points,self.points)
