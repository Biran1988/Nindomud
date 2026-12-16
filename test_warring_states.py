import unittest
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch,Mock
import warring_states as w
import mainland_landmarks,civilian_towns,mainland_high_level,naruto_bridge,sound_five_forest,village_world_payload
import world,combat,commands,storage,whirlpool_fuinjutsu

class WarringStatesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        values=(p["world_state"],p["areas"],p["templates"],p["spawn_points"])
        for mod in (mainland_landmarks,civilian_towns,mainland_high_level,naruto_bridge,sound_five_forest):
            values,_=mod.plan(*values)
        cls.before=values[0]
        (cls.state,cls.areas,cls.custom,cls.spawns),cls.changed=w.plan(*values)

    def test_level_guide_route_from_bamboo(self):
        room = 24506
        for heading, count in (("west", 1), ("south", 2), ("west", 5),
                               ("northwest", 6), ("north", 4)):
            for _ in range(count):
                room = self.state["rooms"][str(room)]["exits"][heading]
        self.assertEqual(room, w.RELIC_ROOM)

    def test_layout_and_population(self):
        self.assertTrue(self.changed)
        self.assertEqual(len(self.state["rooms"])-len(self.before["rooms"]),53)
        ids=set(range(w.DREAM,w.DREAM+45))
        rooms=self.state["rooms"]
        mobs=[m for m in self.custom["mobs"].values() if m.get("leveling_spawn_room") in ids]
        self.assertEqual(len(mobs),244)
        counts=Counter(m["leveling_spawn_room"] for m in mobs)
        for v in ids:
            for d,dest in rooms[str(v)]["exits"].items():
                self.assertIn(dest,ids)
                self.assertEqual(rooms[str(dest)]["exits"][world.OPPOSITE_DIRECTION[d]],v)
            if w.DREAM<v<w.DREAM+41:
                self.assertEqual(counts[v],6)
            if v>=w.DREAM+41:
                self.assertEqual(counts[v],1)
                self.assertEqual(len(rooms[str(v)]["exits"]),1)
        for i,approach in enumerate((w.DREAM+20,w.DREAM+30,w.DREAM+38,w.DREAM+40)):
            self.assertEqual(rooms[str(approach)]["exits"]["east"],w.DREAM+41+i)
        self.assertTrue(all(151<=m["level"]<=175 for m in mobs))
        self.assertFalse(ids&set(self.state["country_expansion_v1"]["groups"]["mainland"]["allowed"]))
        self.assertFalse(w.plan(self.state,self.areas,self.custom,self.spawns)[1])

    def test_touch_wake_combat_and_return(self):
        player=SimpleNamespace(room_vnum=w.RELIC_ROOM,position="standing")
        session=SimpleNamespace(player=player,send=Mock(),combat_target=None,pvp_target=None,pending_cast=None,duel=None)
        with patch.object(world.WORLD,"get",return_value=SimpleNamespace(enabled=True)),\
             patch.object(storage,"save_player"),patch.object(combat,"follow_owner_summon"),\
             patch.object(commands,"cmd_look"),patch.object(whirlpool_fuinjutsu,"blocks_teleport",return_value=False):
            self.assertTrue(w.touch(session,["mirror"]))
            self.assertEqual(player.room_vnum,w.DREAM)
            self.assertEqual(player.position,"standing")
            self.assertEqual(w.defeat_destination(player),w.RELIC_ROOM)
            session.pvp_target=object()
            self.assertTrue(w.wake(session))
            self.assertEqual(player.room_vnum,w.DREAM)
            session.pvp_target=None
            self.assertTrue(w.wake(session))
            self.assertEqual(player.room_vnum,w.RELIC_ROOM)
            self.assertFalse(w.wake(session))
            player.room_vnum=1000
            self.assertFalse(w.touch(session,["mirror"]))
            self.assertIsNone(w.defeat_destination(player))
