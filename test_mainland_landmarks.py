import unittest
from collections import deque
import mainland_landmarks as l
import camp_layout,roadside_encounters as e,village_world_payload
from world import OPPOSITE_DIRECTION

class MainlandLandmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        cls.before=p
        (cls.state,cls.areas,cls.custom,cls.spawn),cls.changed=l.plan(
            p["world_state"],p["areas"],p["templates"],p["spawn_points"])

    def test_sites_have_reciprocal_paths_and_correct_sign_privacy(self):
        self.assertTrue(self.changed)
        rooms=self.state["rooms"]
        before=self.before["world_state"]["rooms"]
        self.assertEqual(len(rooms)-len(before),sum(len(s[-1]) for s in l.SITES))
        meta=self.state["country_expansion_v1"]
        group=meta["groups"]["mainland"]
        for title,route,fraction,base,biome,hidden,scenes in l.SITES:
            ids=set(range(base,base+len(scenes)))
            seen={base};q=deque([base])
            for v in ids:
                self.assertTrue(rooms[str(v)]["enabled"])
                for d,t in rooms[str(v)]["exits"].items():
                    self.assertEqual(rooms[str(t)]["exits"][OPPOSITE_DIRECTION[d]],v)
                    if t not in ids:
                        self.assertIn(t,meta["retained"])
                        self.assertEqual("hidden" in rooms[str(t)]["exit_flags"].get(OPPOSITE_DIRECTION[d],[]),hidden)
            while q:
                for t in rooms[str(q.popleft())]["exits"].values():
                    if t in ids and t not in seen:
                        seen.add(t);q.append(t)
            self.assertEqual(seen,ids)
            self.assertEqual(str(base) in group["targets"],not hidden)
        self.assertFalse(self.areas["mainland road network"]["prototype"])

    def test_camps_cardinal_preserve_all_mobs_and_rooms(self):
        _,_,_,_,info=e.build_plan()
        rooms=self.state["rooms"]
        for camp in info["camps"].values():
            ids=set(camp["trail"]+camp["camp"])
            self.assertEqual(len(ids),17)
            seen={camp["trail"][0]};q=deque(seen)
            while q:
                v=q.popleft()
                for d,t in rooms[str(v)]["exits"].items():
                    self.assertIn(d,camp_layout.CARDINAL)
                    self.assertEqual(rooms[str(t)]["exits"][OPPOSITE_DIRECTION[d]],v)
                    if t in ids and t not in seen:
                        seen.add(t);q.append(t)
            self.assertEqual(seen,ids)
        self.assertTrue(all(self.spawn["points"][k]==v for k,v in self.before["spawn_points"]["points"].items()))
        self.assertFalse(l.plan(self.state,self.areas,self.custom,self.spawn)[1])

    def test_shop(self):
        import shop_flags,consumables
        self.assertTrue(shop_flags.is_shopkeeper_template(self.custom["mobs"]["24401"]))
        self.assertEqual(self.custom["mobs"]["24401"]["shop_items"],[24401])
        self.assertIsNotNone(consumables.find_consumable("A Bowl of Curry of Life"))

if __name__=="__main__":
    unittest.main()
