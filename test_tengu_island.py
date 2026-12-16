import unittest
from collections import Counter
from types import SimpleNamespace
import tengu_island as t
import turtle_island as turtle
import mainland_landmarks,civilian_towns,mainland_high_level,naruto_bridge,sound_five_forest,warring_states,village_world_payload
import world,mob_aggression

class TenguIslandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        values=(p["world_state"],p["areas"],p["templates"],p["spawn_points"])
        for mod in (mainland_landmarks,civilian_towns,mainland_high_level,naruto_bridge,sound_five_forest,warring_states,turtle):
            values,_=mod.plan(*values)
        cls.before=values[0]
        (cls.state,cls.areas,cls.custom,cls.spawns),cls.changed=t.plan(*values)

    def test_live_coordinate_checked_full_population(self):
        self.assertTrue(self.changed)
        self.assertEqual(len(self.state["rooms"])-len(self.before["rooms"]),55)
        coords,edges,groups=t.layout()
        self.assertEqual(len(set(coords.values())),55)
        ids=set(range(t.BASE,t.BASE+55))
        mobs=[m for m in self.custom["mobs"].values() if m.get("leveling_spawn_room") in ids]
        self.assertEqual(len(mobs),404)
        counts=Counter(m["leveling_spawn_room"] for m in mobs)
        player=SimpleNamespace(level=250,village="cloud",clan="")
        for v in ids:
            r=self.state["rooms"][str(v)]
            self.assertTrue(r["enabled"])
            self.assertEqual(r["safe"],v==t.HARBOR)
            for d,dest in r["exits"].items():
                self.assertIn(dest,ids)
                self.assertEqual(coords[dest-t.BASE],tuple(x+dx for x,dx in zip(coords[v-t.BASE],t.DELTA[d])))
                self.assertEqual(self.state["rooms"][str(dest)]["exits"][world.OPPOSITE_DIRECTION[d]],v)
            self.assertEqual(counts[v],0 if v==t.HARBOR else 1 if v-t.BASE in t.BOSSES else 8)
        self.assertTrue(all(176<=m["level"]<=200 and mob_aggression.targets_player(m,player,m["level"]) for m in mobs))
        area=next(a for a in self.areas.values() if a["vnum_start"]==20501 and a["vnum_end"]==30500)
        self.assertFalse(area["prototype"])
        self.assertEqual(area["prototype_owner"],"")
        self.assertFalse(t.plan(self.state,self.areas,self.custom,self.spawns)[1])
        self.assertFalse(ids&set(self.state["country_expansion_v1"]["groups"]["mainland"]["allowed"]))

    def test_fixed_port_preserves_moving_harbor(self):
        entries,_=turtle.add_port([])
        ports,changed=t.add_port(entries)
        self.assertTrue(changed)
        self.assertEqual(ports[0],entries[0])
        self.assertEqual(ports[1]["room_vnum"],t.HARBOR)
        self.assertFalse(ports[1].get("moving_turtle",False))
        self.assertFalse(t.add_port(ports)[1])

    def test_help_level_contains_rank_ranges_and_travel_directions(self):
        import help_refresh
        body=help_refresh.PAGES["level"]
        for label in ("Student","Genin","Chuunin","Special Jounin","Jounin","176-200","Tengu Island","201-225","Turtle Island","226-250"):
            self.assertIn(label.casefold(),body.casefold())
        for route in ("COURSE TENGU ISLAND", "DOCK TENGU ISLAND",
                      "TOUCH MIRROR", "PERFORM TRACK BAMBOO SEED MERCHANT"):
            self.assertIn(route, body)
        turtle = body.split("201-225")[1].split("226-250")[0]
        self.assertNotRegex(turtle, r"[XZ] [0-9]+|COURSE|DOCK|LAUNCH|PERFORM TRACK")
        for forbidden in ("VNUM","Whisperwood Trail","Iron Ascension"):
            self.assertNotIn(forbidden,body)
