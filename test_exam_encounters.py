import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import combat, chunin_exam, exam_encounters, forest_of_death_grid, world, programs, storage

class ExamEncountersTests(unittest.TestCase):
    def test_population_and_live_flags(self):
        rooms=forest_of_death_grid.build_rooms(); rooms[670]=forest_of_death_grid.build_final_room()
        rooms[45].safe=True; rooms[45].flags.append('safe')
        local={v+10000:world.Room(v+10000, 'Regional trial', '', exits={d:k+10000 for d,k in r.exits.items()}) for v,r in rooms.items()}
        rooms.update(local)
        route=dict(entrance=10045,tower=10357,arena=10670,exam_rooms=list(range(10045,10671)),theme='Desert',kage='Kazekage')
        registry={'leaf':dict(vnum_start=1,vnum_end=2500,prototype=True),'sand':dict(vnum_start=10001,vnum_end=12500,prototype=True),'unrelated':dict(vnum_start=20000,vnum_end=20100,prototype=True)}
        with patch.object(world.WORLD,'rooms',rooms),patch.object(combat,'MOB_TEMPLATES',{}),patch.object(combat,'MOBS_BY_ROOM',{}),patch.object(combat,'_respawn_queue',[]),patch('chunin_exam.local_routes',return_value={'sand':route}),patch.object(storage,'load_areas',return_value=registry),patch.object(storage,'save_areas') as saved:
            exam_encounters.install(); saved.assert_called_once()
            self.assertFalse(registry['leaf']['prototype']);self.assertFalse(registry['sand']['prototype']);self.assertTrue(registry['unrelated']['prototype'])
            self.assertFalse(rooms[45].safe);self.assertFalse(rooms[357].safe);self.assertTrue(rooms[670].safe)
            self.assertEqual(sum(map(len,combat.MOBS_BY_ROOM.values())),626)
            for place, mobs in combat.MOBS_BY_ROOM.items():
                for m in mobs:
                    t=combat.MOB_TEMPLATES[m.template_vnum]
                    self.assertGreater(m.level,35);self.assertIn('Wander',t['act_flags']);self.assertIn('aggressive_everyone',t['act_flags'])
                    self.assertNotIn(670 if place<10000 else 10670,t['roadside_patrol_vnums'])
                    self.assertEqual(t['mob_programs'][0]['args'],'5' if t['country_animal'] else '10')
                    if t['country_animal'] and place>10000: self.assertIn(m.name,exam_encounters.WILDLIFE['sand'])
            exam_encounters.install();self.assertEqual(sum(map(len,combat.MOBS_BY_ROOM.values())),626)
            m=combat.mobs_in_room(45)[0]; combat.MOBS_BY_ROOM[45].remove(m);m.room_vnum=46;combat.MOBS_BY_ROOM.setdefault(46,[]).append(m)
            combat.remove_mob(m);self.assertEqual(combat._respawn_queue[-1][2],45)
            with patch('time.time',return_value=combat._respawn_queue[-1][0]+1):combat.process_respawns()
            self.assertEqual(len(combat.mobs_in_room(45)),1)
    def test_confiscation_and_drop_odds(self):
        h,e=chunin_exam.SCROLLS;p=NS(name='Test',inventory=[h,h,'Kunai'],backpack_contents={'bag':[h]},room_vnum=45,in_chunin_exam=True,village='leaf')
        self.assertFalse(chunin_exam.consume_both_scrolls(p));p.backpack_contents['bag'] += [e,e,'Rope']
        self.assertTrue(chunin_exam.consume_both_scrolls(p));self.assertEqual(p.inventory,['Kunai']);self.assertEqual(p.backpack_contents['bag'],['Rope'])
        sess=NS(player=p,send=lambda x:None);mob=NS(room_vnum=45)
        for chance in (5,10):
            with patch('chunin_exam.local_routes',return_value={}),patch('random.randint',return_value=chance+1):programs.run_action(sess,'exam_scroll_drop',str(chance),mob=mob)
            self.assertEqual(p.inventory,['Kunai'])
        with patch('chunin_exam.local_routes',return_value={}),patch('random.randint',return_value=5),patch('random.choice',return_value=h):
            programs.run_action(sess,'exam_scroll_drop','5',mob=mob);programs.run_action(sess,'exam_scroll_drop','5',mob=mob)
        self.assertEqual(p.inventory.count(h),2)
