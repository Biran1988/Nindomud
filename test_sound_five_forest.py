import unittest
from collections import Counter
from unittest.mock import patch
import sound_five_forest as f
import mainland_landmarks,civilian_towns,mainland_high_level,naruto_bridge,village_world_payload
import combat,world,mob_balance

class SoundFiveForestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        values=(p["world_state"],p["areas"],p["templates"],p["spawn_points"])
        for mod in (mainland_landmarks,civilian_towns,mainland_high_level,naruto_bridge):
            values,_=mod.plan(*values)
        cls.before=values[0]
        (cls.state,cls.areas,cls.custom,cls.spawns),cls.changed=f.plan(*values)

    def test_live_connected_density_and_directions(self):
        self.assertTrue(self.changed)
        rooms=self.state["rooms"]
        self.assertEqual(len(rooms)-len(self.before["rooms"]),45)
        ids=set(range(f.BASE,f.BASE+45))
        mobs=[m for m in self.custom["mobs"].values() if m.get("leveling_spawn_room") in ids]
        self.assertEqual(len(mobs),221)
        counts=Counter(m["leveling_spawn_room"] for m in mobs)
        data=f.scenes()
        for i,scene in enumerate(data):
            room=rooms[str(f.BASE+i)]
            self.assertTrue(room["enabled"])
            for d,dest in room["exits"].items():
                self.assertIn(d,f.CARDINAL)
                self.assertEqual(rooms[str(dest)]["exits"][world.OPPOSITE_DIRECTION[d]],f.BASE+i)
            if scene[-1] in f.GRID:
                self.assertEqual(counts[f.BASE+i],6)
            elif scene[-1] in ("mini","boss"):
                self.assertEqual(counts[f.BASE+i],1)
                self.assertEqual(len(room["exits"]),1)
        for mob in mobs:
            self.assertTrue(121<=mob["level"]<=150)
            if "Wander" in mob["act_flags"]:
                section=data[mob["leveling_spawn_room"]-f.BASE][-1]
                self.assertTrue(all(data[v-f.BASE][-1]==section for v in mob["roadside_patrol_vnums"]))
        self.assertFalse(f.plan(self.state,self.areas,self.custom,self.spawns)[1])

    def test_five_bosses_and_relics(self):
        templates={v:self.custom["mobs"][str(v)] for v in range(26501,26506)}
        self.assertEqual([m["short_desc"] for m in templates.values()],["Jirobo","Kidomaru","Tayuya","Sakon and Ukon","Kimimaro Kaguya"])
        with patch.object(combat,"MOB_TEMPLATES",templates),patch.object(combat,"MOBS_BY_ROOM",{}):
            for i,(v,t) in enumerate(templates.items()):
                self.assertEqual(t["mob_programs"][0]["args"],f"5 {f.RELIC_BASE+i}")
                self.assertEqual(self.custom["items"][str(f.RELIC_BASE+i)]["level"],t["level"])
                live=combat.spawn_mob(v,t["leveling_spawn_room"])
                self.assertGreater(live.max_health,mob_balance.hp_for_level(live.level))
