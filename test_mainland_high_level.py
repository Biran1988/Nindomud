import unittest
from collections import Counter
from unittest.mock import patch
import mainland_high_level as h
import mainland_landmarks,civilian_towns,village_world_payload
import combat,mob_balance,mainland_road_names,world

class HighLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        (s,a,c,sp),_=mainland_landmarks.plan(p["world_state"],p["areas"],p["templates"],p["spawn_points"])
        (s,a,c,sp),_=civilian_towns.plan(s,a,c,sp)
        cls.before=s
        (cls.state,cls.areas,cls.custom,cls.spawns),cls.changed=h.plan(s,a,c,sp)

    def test_areas_density_and_hidden_entry(self):
        self.assertTrue(self.changed)
        meta=self.state["country_expansion_v1"]
        rooms=self.state["rooms"]
        self.assertEqual(len(rooms)-len(self.before["rooms"]),69)
        specs=mainland_road_names._catalog()[3]
        mobs=[m for m in self.custom["mobs"].values() if "leveling_spawn_room" in m]
        counts=Counter(m["leveling_spawn_room"] for m in mobs)
        for title,base,route,fraction,hidden,scenes in h.ZONES:
            ids=set(range(base,base+len(scenes)))
            if base==h.WAR:
                ids.add(h.OBITO_ROOM)
            for i,(_,_,_,_,section) in enumerate(scenes):
                v=base+i
                r=rooms[str(v)]
                self.assertTrue(r["enabled"])
                if section not in ("","mini","boss"):
                    self.assertGreaterEqual(counts[v],5)
                for d,dest in r["exits"].items():
                    rev=world.OPPOSITE_DIRECTION[d]
                    self.assertEqual(rooms[str(dest)]["exits"][rev],v)
                    if dest not in ids:
                        self.assertIn(dest,meta["retained"])
                        self.assertEqual(specs[dest][0],route)
                        self.assertEqual("hidden" in rooms[str(dest)]["exit_flags"].get(rev,[]),hidden)
                        if hidden:
                            self.assertIn("snakeskin",rooms[str(dest)]["description"])
                if section in ("mini","boss"):
                    self.assertEqual(len(r["exits"]),1)
                    self.assertEqual(counts[v],1)
            self.assertEqual(str(base) in meta["groups"]["mainland"]["targets"],not hidden)
            self.assertEqual(base in meta["groups"]["mainland"]["allowed"],not hidden)
            for m in mobs:
                if m["leveling_spawn_room"] not in ids:
                    continue
                self.assertTrue(91<=m["level"]<=120 if hidden else 226<=m["level"]<=250)
                if "Wander" in m["act_flags"]:
                    patrol=m["roadside_patrol_vnums"]
                    self.assertTrue(patrol and set(patrol)<=ids)
                    self.assertTrue(all(scenes[v-base][-1] not in ("","mini","boss") for v in patrol))
        self.assertFalse(h.plan(self.state,self.areas,self.custom,self.spawns)[1])

    def test_bosses_scaled_and_rare_rewards(self):
        selected={v:self.custom["mobs"][str(v)] for v,*_ in h.BOSSES}
        self.assertEqual(len(selected),4)
        with patch.object(combat,"MOB_TEMPLATES",selected),patch.object(combat,"MOBS_BY_ROOM",{}):
            for v,m in selected.items():
                self.assertIn("Sentinel",m["act_flags"])
                self.assertEqual(m["mob_programs"][0]["args"].split()[0],"5")
                live=combat.spawn_mob(v,m["leveling_spawn_room"])
                self.assertGreater(live.max_health,mob_balance.hp_for_level(live.level))
                self.assertEqual(live.chakra_nature,m["leveling_element"])

    def test_snakes_no_ninja_jutsu(self):
        selected={int(v):m for v,m in self.custom["mobs"].items() if m.get("leveling_animal")}
        self.assertGreater(len(selected),30)
        v,m=next(iter(selected.items()))
        with patch.object(combat,"MOB_TEMPLATES",selected),patch.object(combat,"MOBS_BY_ROOM",{}):
            live=combat.spawn_mob(v,m["leveling_spawn_room"])
            self.assertIsNone(live.primary_class)

    def test_war_allied_and_obito(self):
        mobs=self.custom["mobs"]
        for i,(*_,section) in enumerate(h.WAR_SCENES):
            if section in ("front","middle","kage"):
                local=[m for m in mobs.values() if m.get("leveling_spawn_room")==h.WAR+i]
                self.assertGreaterEqual(len(local),10)
                self.assertEqual(sum(m["short_desc"].startswith("an Allied Shinobi Forces") for m in local),5)
        self.assertEqual(len(self.state["rooms"][str(h.OBITO_ROOM)]["exits"]),1)
        obito=mobs[str(h.OBITO_MOB)]
        self.assertEqual(obito["level"],248)
        self.assertEqual(obito["mob_programs"][0]["args"],f"5 {h.OBITO_RELIC}")
        self.assertIn("Sentinel",obito["act_flags"])
