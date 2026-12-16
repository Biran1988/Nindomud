"""Regional temple connectivity, crystal checks, density and boss scaling."""
import unittest
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch
import regional_temples as t
import village_world_payload
import country_forest_layout
import world,combat,mob_balance

class TempleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        state,areas,_=country_forest_layout.plan(p["world_state"],p["areas"])
        (cls.state,cls.areas,cls.custom,cls.spawns),changed=t.plan(state,areas,p["templates"],p["spawn_points"])
        assert changed

    def test_population_reciprocal_exits_and_drop_rules(self):
        rooms=self.state["rooms"]
        for first in t.REGIONS:
            base=t.start(first)
            with self.subTest(region=first):
                for v in range(base,base+len(t.ROOMS)):
                    for d,dest in rooms[str(v)]["exits"].items():
                        self.assertEqual(rooms[str(dest)]["exits"][world.OPPOSITE_DIRECTION[d]],v)
                    self.assertTrue(rooms[str(v)]["enabled"])
                area=next(a for a in self.areas.values() if a["vnum_start"]<=base<=a["vnum_end"])
                self.assertFalse(area["prototype"])
                local={int(v):m for v,m in self.state["mobs"].items() if base<=int(v)<base+125 and "temple_spawn_room" in m}
                counts=Counter(m["temple_spawn_room"] for m in local.values())
                for i in (*t.OUTSIDE,*t.INSIDE):
                    self.assertGreaterEqual(counts[base+i],5)
                for m in local.values():
                    place=m["temple_spawn_room"]-base
                    if place in t.OUTSIDE:
                        self.assertEqual(set(m["roadside_patrol_vnums"]),{base+i for i in t.OUTSIDE})
                        self.assertTrue(35<=m["level"]<50)
                        self.assertEqual(m["mob_programs"][0]["args"].split()[0],"10")
                    elif place in t.INSIDE:
                        self.assertEqual(set(m["roadside_patrol_vnums"]),{base+i for i in t.INSIDE})
                        self.assertTrue(50<=m["level"]<=65)
                    else:
                        self.assertIn("Sentinel",m["act_flags"])
                        if place in (t.BOSS_A,t.BOSS_B):
                            self.assertEqual(m["mob_programs"][0]["args"].split()[0],"5")
                            self.assertEqual(m["level"],65)
                        if place==t.GUARD:
                            self.assertIn("Immortal",m["act_flags"])
        self.assertFalse(t.plan(self.state,self.areas,self.custom,self.spawns)[1])

    def test_consumed_local_crystals_and_free_exit(self):
        base=t.start(33001)
        records=self.state["rooms"]
        rooms={v:world.Room(**records[str(v)]) for v in range(base,base+len(t.ROOMS))}
        p=SimpleNamespace(room_vnum=base+t.GUARD,inventory=list(t.crystal_names(33001))[:-1])
        s=SimpleNamespace(player=p,account=None,send=lambda line: None)
        with patch.object(world.WORLD,"rooms",rooms):
            self.assertIn("Missing",t.denial(s,base+t.ENTRY))
            before = p.inventory.copy()
            self.assertFalse(t.pass_gate(s,base+t.GUARD,base+t.ENTRY))
            self.assertEqual(p.inventory, before)
            p.inventory=list(t.crystal_names(38001))
            self.assertIn("Missing",t.denial(s,base+t.ENTRY))
            p.inventory=list(t.crystal_names(33001))
            before=list(p.inventory)
            self.assertEqual(t.denial(s,base+t.ENTRY),"")
            self.assertEqual(p.inventory,before)
            self.assertTrue(t.denial(s,base+t.BOSS_A))
            p.inventory += [before[0], "A Satin Backpack"]
            p.backpack_contents = {"6": ["Apple"]}
            self.assertTrue(t.pass_gate(s,base+t.GUARD,base+t.ENTRY))
            self.assertEqual(p.inventory, [before[0], "A Satin Backpack"])
            self.assertEqual(p.backpack_contents, {"1": ["Apple"]})
            p.room_vnum=base+t.ENTRY
            self.assertTrue(t.pass_gate(s,base+t.ENTRY,base+t.GUARD))
            self.assertEqual(p.inventory, [before[0], "A Satin Backpack"])
            self.assertEqual(t.denial(s,base+t.GUARD),"")
            self.assertEqual(t.denial(s,base+10),"")

    def test_walk_charges_each_region_only_on_entry(self):
        import commands, models
        from unittest.mock import Mock
        for first in t.REGIONS:
            base = t.start(first)
            gate, entry = base + t.GUARD, base + t.ENTRY
            rooms = {v: world.Room(**self.state["rooms"][str(v)]) for v in (gate, entry)}
            player = models.Player("Walker", "Walker", level=45, village="leaf")
            player.room_vnum = gate
            player.inventory = list(t.crystal_names(first))
            player.stamina = 1
            session = SimpleNamespace(player=player, account=None, combat_target=None,
                                      trade=None, send=Mock(), broadcast_room=Mock())
            with self.subTest(region=first), patch.object(world.WORLD, "rooms", rooms), \
                 patch.object(combat, "mobs_in_room", return_value=[]), \
                 patch.object(commands, "cmd_look"), patch.object(commands, "_fire_enter_triggers"), \
                 patch.object(commands.random, "randint", return_value=2):
                commands.cmd_move(session, "north")
                self.assertEqual(player.inventory, list(t.crystal_names(first)))
                player.stamina = 10
                commands.cmd_move(session, "north")
                self.assertEqual(player.room_vnum, entry, session.send.call_args_list)
                self.assertEqual(player.inventory, [])
                commands.cmd_move(session, "south")
                self.assertEqual(player.room_vnum, gate)
                commands.cmd_move(session, "north")
                self.assertEqual(player.room_vnum, gate)

    def test_champions_use_regional_styles(self):
        self.assertEqual(set(t.CHAMPIONS),{spec[0] for spec in t.REGIONS.values()})
        for first,spec in t.REGIONS.items():
            base=t.start(first)
            element_a,element_b,class_a,class_b=t.CHAMPIONS[spec[0]]
            bosses={m["temple_spawn_room"]:m for m in self.state["mobs"].values()
                    if m.get("temple_spawn_room") in (base+t.BOSS_A,base+t.BOSS_B)}
            self.assertEqual((bosses[base+t.BOSS_A]["temple_element"],bosses[base+t.BOSS_A]["primary_class"]),(element_a,class_a))
            self.assertEqual((bosses[base+t.BOSS_B]["temple_element"],bosses[base+t.BOSS_B]["primary_class"]),(element_b,class_b))

    def test_special_scaling_and_chakra_nature(self):
        base=t.start(33001)
        selected={int(v):m for v,m in self.state["mobs"].items() if base<=int(v)<base+125 and m.get("temple_spawn_room") in (base+t.MINI,base+t.BOSS_A,base+t.BOSS_B)}
        with patch.object(combat,"MOB_TEMPLATES",selected),patch.object(combat,"MOBS_BY_ROOM",{}):
            for v,m in selected.items():
                live=combat.spawn_mob(v,m["temple_spawn_room"])
                self.assertGreater(live.max_health,mob_balance.hp_for_level(live.level))
                self.assertEqual(live.chakra_nature,m["temple_element"])

if __name__=="__main__":
    unittest.main()
