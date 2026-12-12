import random
import unittest
import summon_hideouts as h
import village_world_payload
from world import OPPOSITE_DIRECTION
import data_summons

class HideoutsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()['world']
        cls.original=p
        cls.output, changed=h.plan(p['world_state'],p['areas'],p['templates'],p['spawn_points'],random.Random(7))
        assert changed

    def test_hidden_entrances_and_named_elders(self):
        state,registry,custom,spawns=self.output
        rooms=state['rooms']; records=state['country_expansion_v1'][h.MARKER]
        self.assertEqual(set(records),set(data_summons.CONTRACTS))
        for family,r in records.items():
            anchor,d,base=r['anchor'],r['direction'],r['first']
            self.assertEqual(rooms[str(anchor)]['exit_flags'][d],['hidden'])
            self.assertEqual(rooms[str(anchor)]['exits'][d],base)
            self.assertEqual(rooms[str(base)]['exits'][OPPOSITE_DIRECTION[d]],anchor)
            area=next(a for a in registry.values() if a['vnum_start']==base)
            self.assertFalse(area['prototype'])
            for v in range(base,base+4):
                for heading,dest in rooms[str(v)]['exits'].items():
                    self.assertEqual(rooms[str(dest)]['exits'][OPPOSITE_DIRECTION[heading]],v)
            elder=custom['mobs'][str(base)]
            self.assertIn('SummonElder',elder['act_flags'])
            self.assertEqual(elder['summon_family'],family)
            self.assertGreaterEqual(elder['level'],200)
            self.assertIn(f'mob:{base}:{base+3}',spawns['points'])
            for v in range(base,base+1+len(h.SPECS[family][-1])):
                self.assertGreaterEqual(custom['mobs'][str(v)]['level'],200)
                self.assertNotIn('Aggressive',custom['mobs'][str(v)]['act_flags'])
        self.assertFalse(any('SummonElder' in t.get('act_flags',[]) and 'village' in t.get('short_desc','').lower() for t in state['mobs'].values()))
        self.assertFalse(h.plan(*self.output)[1])
        self.assertNotIn(h.MARKER,self.original['world_state']['country_expansion_v1'])
