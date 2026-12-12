import unittest
from collections import Counter
from unittest.mock import patch
from types import SimpleNamespace
import naruto_bridge as b
import mainland_landmarks,civilian_towns,mainland_high_level,village_world_payload
import combat,world

class NarutoBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        (s,a,c,sp),_=mainland_landmarks.plan(p["world_state"],p["areas"],p["templates"],p["spawn_points"])
        (s,a,c,sp),_=civilian_towns.plan(s,a,c,sp)
        (s,a,c,sp),_=mainland_high_level.plan(s,a,c,sp)
        cls.before=s
        (cls.state,cls.areas,cls.custom,cls.spawns),cls.changed=b.plan(s,a,c,sp)

    def test_live_layout_population_and_bosses(self):
        self.assertTrue(self.changed)
        rooms=self.state["rooms"]
        self.assertEqual(len(rooms)-len(self.before["rooms"]),30)
        mobs=self.custom["mobs"]
        ids=set(range(b.BASE,b.BASE+len(b.SCENES)))
        counts=Counter(m["leveling_spawn_room"] for m in mobs.values()
                       if m.get("leveling_spawn_room") in ids and m["short_desc"]!="Gato")
        for i,scene in enumerate(b.SCENES):
            v=b.BASE+i
            room=rooms[str(v)]
            self.assertTrue(room["enabled"])
            for d,dest in room["exits"].items():
                self.assertEqual(rooms[str(dest)]["exits"][world.OPPOSITE_DIRECTION[d]],v)
                if dest not in ids:
                    self.assertIn(dest,self.state["country_expansion_v1"]["retained"])
            if scene[-1] in b.BANDS:
                self.assertEqual(counts[v],5)
        for v,level in ((b.HAKU,89),(b.ZABUZA,90)):
            self.assertEqual(mobs[str(v)]["level"],level)
            self.assertIn("Sentinel",mobs[str(v)]["act_flags"])
        self.assertEqual(len(rooms[str(b.ZABUZA_ROOM)]["exits"]),1)
        self.assertEqual(len(rooms[str(b.HAKU_ROOM)]["exits"]),1)
        self.assertEqual(len([p for p in self.spawns["points"].values() if p["room_vnum"] in ids]),137)
        self.assertFalse(any(p["vnum"]==b.GATO and p["kind"]=="mob" for p in self.spawns["points"].values()))
        self.assertFalse(b.plan(self.state,self.areas,self.custom,self.spawns)[1])

    def test_gato_is_weak_and_only_spawned_after_zabuza_defeat(self):
        templates={v:self.custom["mobs"][str(v)] for v in (b.HAKU,b.ZABUZA,b.GATO)}
        session=SimpleNamespace()
        with patch.object(combat,"MOB_TEMPLATES",templates),patch.object(combat,"MOBS_BY_ROOM",{}),\
             patch.object(world.WORLD,"get",return_value=SimpleNamespace()),\
             patch.object(combat,"_broadcast_to_room"),patch.object(combat,"_respawn_queue",[]):
            z=combat.spawn_mob(b.ZABUZA,b.ZABUZA_ROOM)
            self.assertFalse(b.on_defeat(session,z))
            h=combat.spawn_mob(b.HAKU,b.HAKU_ROOM)
            h.health=0
            self.assertFalse(b.on_defeat(session,h))
            z.health=0
            self.assertTrue(b.on_defeat(session,z))
            self.assertFalse(b.on_defeat(session,z))
            gato=next(m for m in combat.mobs_in_room(b.ZABUZA_ROOM) if m.template_vnum==b.GATO)
            self.assertEqual(gato.max_health,50)
            self.assertEqual(gato.damage_dice,"0d1+0")
            self.assertEqual(gato.ryo_reward,25000)
            self.assertIsNone(gato.primary_class)
            self.assertFalse(gato.respawns)
            combat.remove_mob(gato)
            self.assertEqual(combat._respawn_queue,[])
            self.assertFalse(b.on_defeat(session,z))
            z2=combat.spawn_mob(b.ZABUZA,b.ZABUZA_ROOM)
            z2.health=0
            self.assertTrue(b.on_defeat(session,z2))
