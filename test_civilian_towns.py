import unittest
from types import SimpleNamespace
from unittest.mock import patch
import civilian_towns as t
import mainland_landmarks,village_world_payload,combat,commands,olc,data_crafting
import village_diplomacy
from world import OPPOSITE_DIRECTION

class CivilianTownsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        (s,a,c,sp),_=mainland_landmarks.plan(p["world_state"],p["areas"],p["templates"],p["spawn_points"])
        cls.before=s
        (cls.state,cls.areas,cls.custom,cls.spawns),cls.changed=t.plan(s,a,c,sp)

    def test_kinto_replaces_both_tool_shops_on_new_and_existing_worlds(self):
        import kinto_tools as k
        result, changed = k.plan(self.state, self.areas, self.custom, self.spawns)
        self.assertTrue(changed)
        state, areas, custom, spawns = result
        for v, room in ((24701,24518), (24705,24507)):
            self.assertNotIn(str(v), state["mobs"])
            self.assertNotIn(str(v), custom["mobs"])
            self.assertNotIn(f"mob:{v}:{room}", spawns["points"])
            self.assertNotIn("Tool", state["rooms"][str(room)]["name"])
            self.assertTrue(state["rooms"][str(room)]["exits"])
        self.assertIn(str(k.MOB), state["mobs"])
        self.assertIn(str(24704), custom["mobs"])
        self.assertFalse(k.plan(*result)[1])
        state["mobs"]["24705"] = self.state["mobs"]["24705"]
        updated, changed = k.plan(*result)
        self.assertTrue(changed)
        self.assertNotIn("24705", updated[0]["mobs"])

    def test_layouts_safe_and_connected(self):
        self.assertTrue(self.changed)
        self.assertEqual([len(r) for *_,r in t.TOWNS],[20,10,35])
        rooms=self.state["rooms"]
        self.assertEqual(len(rooms)-len(self.before["rooms"]),65)
        for title,route,fraction,base,scenes in t.TOWNS:
            for v in range(base,base+len(scenes)):
                r=rooms[str(v)]
                self.assertTrue(r["safe"] and r["enabled"])
                self.assertIn("safe",r["flags"])
                for d,dest in r["exits"].items():
                    if v==t.BATH:
                        self.assertEqual((d,dest),("outside",t.RECEPTION))
                    else:
                        self.assertEqual(rooms[str(dest)]["exits"][OPPOSITE_DIRECTION[d]],v)
        self.assertNotIn(t.BATH,rooms[str(t.RECEPTION)]["exits"].values())
        self.assertFalse(t.plan(self.state,self.areas,self.custom,self.spawns)[1])

    def test_bamboo_prices_and_exact_products(self):
        templates={int(k):v for k,v in self.custom["mobs"].items()}
        fish=SimpleNamespace(template_vnum=24702)
        farm=SimpleNamespace(template_vnum=24703)
        with patch.object(combat,"MOB_TEMPLATES",templates):
            self.assertTrue(commands._npc_shop_accepts(fish,"A Trout","food"))
            self.assertFalse(commands._npc_shop_accepts(fish,"A Cooked Trout","food"))
            self.assertFalse(commands._npc_shop_accepts(farm,"A Trout","food"))
            self.assertTrue(commands._npc_shop_accepts(farm,"A Bundle of Cotton","misc"))
            self.assertEqual(commands._npc_shop_sale_multiplier(fish),1.5)
            self.assertEqual(commands._npc_shop_sale_multiplier(farm),2.25)
            tools={}
            for i,kind in enumerate(t.TOOL_KINDS):
                o=olc.default_object(i,data_crafting.job_tool_name(kind,"chakra"))
                o.update(item_type="tool",cost=90000)
                tools[i]=o
            with patch.object(olc,"OBJECT_TEMPLATES",tools):
                master=SimpleNamespace(template_vnum=t.MASTER)
                self.assertEqual(combat.mob_shop_items(master),list(range(6)))
                self.assertEqual(t.buy_price(master,0,tools[0],90000),250000)
                for i in range(1,6):
                    self.assertEqual(t.buy_price(master,i,tools[i],90000),500000)
                self.assertEqual(t.buy_price(fish,0,tools[0],90000),90000)

    def test_games_and_toys(self):
        mobs=self.custom["mobs"]
        games=[m["town_game"] for m in mobs.values() if m.get("town_game")]
        self.assertEqual([games.count(g) for g in ("slots","gamble","roulette")],[6,4,2])
        self.assertTrue(all(m["gambler"] for m in mobs.values() if m.get("town_game")))
        for i in range(24):
            self.assertEqual(self.custom["items"][str(24801+i)]["item_type"],"misc")

    def test_bulk_purchase_respects_master_price(self):
        from unittest.mock import Mock
        name=data_crafting.job_tool_name("rod","chakra")
        o=olc.default_object(20005,name)
        o.update(item_type="tool",cost=90000)
        template=self.custom["mobs"][str(t.MASTER)]
        dealer=SimpleNamespace(template_vnum=t.MASTER,player_shop_owner=None,name="master merchant")
        player=SimpleNamespace(room_vnum=t.BAMBOO+17,ryo=999999,inventory=[])
        session=SimpleNamespace(player=player,send=Mock())
        with patch.object(combat,"MOB_TEMPLATES",{t.MASTER:template}),\
             patch.object(olc,"OBJECT_TEMPLATES",{20005:o}),\
             patch.object(commands,"_find_shopkeeper",return_value=dealer),\
             patch.object(commands,"_own_kage_chamber",return_value=False),\
             patch.object(commands.npc_schedules,"shop_is_open",return_value=True),\
             patch.object(village_diplomacy,"village_at",return_value=None),\
             patch.object(commands.playershops,"purchase_level_error",return_value=None),\
             patch("village_economy.price",return_value=90000),\
             patch("crafted_provenance.denied",return_value=False),\
             patch.object(commands,"_fire_item_trigger"):
            commands._buy_multiple(session,["2","fishing rod"])
        self.assertEqual(player.ryo,499999)
        self.assertEqual(player.inventory,[name,name])

    def test_existing_price_notice_updates_without_rebuilding_town(self):
        from copy import deepcopy
        state=deepcopy(self.state)
        room=state["rooms"][str(t.BAMBOO+17)]
        room["description"]="Masterwork Chakra Steel Heartwood tools cost 500,000 ryo each. Normal profession level requirements apply."
        (updated,_,_,_),changed=t.plan(state,self.areas,self.custom,self.spawns)
        self.assertTrue(changed)
        self.assertEqual(updated["rooms"][str(t.BAMBOO+17)]["description"],"Masterwork Chakra Steel Heartwood fishing rods cost 250,000 ryo. Other masterwork tools cost 500,000 ryo each. Normal profession level requirements apply.")
        room["description"]="Masterwork Chakra Steel Heartwood fishing rods cost 250,000 ryo. Other masterwork tools cost 500,000 ryo each. Normal profession level requirements apply."
        self.assertEqual(updated,state)
