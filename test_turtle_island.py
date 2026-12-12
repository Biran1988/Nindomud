import unittest
from unittest.mock import patch
from collections import Counter
import turtle_island as t
import mainland_landmarks,civilian_towns,mainland_high_level,naruto_bridge,sound_five_forest,warring_states,village_world_payload
import world,combat

class TurtleIslandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        values=(p["world_state"],p["areas"],p["templates"],p["spawn_points"])
        for mod in (mainland_landmarks,civilian_towns,mainland_high_level,naruto_bridge,sound_five_forest,warring_states):
            values,_=mod.plan(*values)
        cls.before=values[0]
        (cls.state,cls.areas,cls.custom,cls.spawns),cls.changed=t.plan(*values)

    def test_geometry_population_and_ocean_isolation(self):
        self.assertTrue(self.changed)
        self.assertEqual(len(self.state["rooms"])-len(self.before["rooms"]),65)
        coords,edges,groups=t.layout()
        self.assertEqual(len(set(coords.values())),65)
        ids=set(range(t.BASE,t.BASE+65))
        mobs=[m for m in self.custom["mobs"].values() if m.get("leveling_spawn_room") in ids]
        self.assertEqual(len(mobs),358)
        counts=Counter(m["leveling_spawn_room"] for m in mobs)
        delta={"north":(0,1),"south":(0,-1),"east":(1,0),"west":(-1,0)}
        for v in ids:
            r=self.state["rooms"][str(v)]
            x,y=coords[v-t.BASE]
            for d,dest in r["exits"].items():
                dx,dy=delta[d]
                self.assertIn(dest,ids)
                self.assertEqual(coords[dest-t.BASE],(x+dx,y+dy))
                self.assertEqual(self.state["rooms"][str(dest)]["exits"][world.OPPOSITE_DIRECTION[d]],v)
            self.assertEqual(counts[v],0 if v-t.BASE in (0,56) else 1 if v-t.BASE in t.SPECIAL else 6)
        self.assertTrue(all(201<=m["level"]<=225 for m in mobs))
        import mob_aggression
        from types import SimpleNamespace
        self.assertTrue(all(mob_aggression.targets_player(m,SimpleNamespace(level=250,village="cloud",clan=""),m["level"]) for m in mobs))
        self.assertFalse(t.plan(self.state,self.areas,self.custom,self.spawns)[1])
        self.assertFalse(ids&set(self.state["country_expansion_v1"]["groups"]["mainland"]["allowed"]))

    def test_moving_port(self):
        entries,changed=t.add_port([{"name":"Old Port","x":16000,"z":15500,"room_vnum":1}])
        self.assertTrue(changed)
        p=entries[-1]
        self.assertEqual(p["room_vnum"],t.HARBOR)
        self.assertNotEqual(t.position(p,0),t.position(p,t.PERIOD/4))
        self.assertAlmostEqual(t.position(p,0)[0],t.position(p,t.PERIOD)[0])
        self.assertFalse(t.add_port(entries)[1])

    def test_aggression_migrates_existing_island_only(self):
        from copy import deepcopy
        state,custom=deepcopy(self.state),deepcopy(self.custom)
        state["country_expansion_v1"].pop(t.AGGRESSION_MARKER)
        for table in (state["mobs"],custom["mobs"]):
            for mob in table.values():
                if t.BASE<=mob.get("leveling_spawn_room",0)<t.BASE+t.COUNT:
                    mob["act_flags"].remove("aggressive_everyone")
        (s,_,c,_),changed=t.plan(state,self.areas,custom,self.spawns)
        self.assertTrue(changed)
        for old,new in ((state["mobs"],s["mobs"]),(custom["mobs"],c["mobs"])):
            for k,m in new.items():
                if t.BASE<=m.get("leveling_spawn_room",0)<t.BASE+t.COUNT:
                    self.assertIn("aggressive_everyone",m["act_flags"])
                else:
                    self.assertEqual(m,old[k])
        self.assertEqual(s["rooms"],state["rooms"])
