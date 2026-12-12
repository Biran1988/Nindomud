import unittest
from copy import deepcopy
import country_road_names as roads
import country_forest_layout,regional_temples,village_world_payload

class CountryRoadNamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=village_world_payload.load()["world"]
        state,areas,_=country_forest_layout.plan(p["world_state"],p["areas"])
        (cls.before,_,_,_),_=regional_temples.plan(state,areas,p["templates"],p["spawn_points"])
        cls.after,cls.changed=roads.plan(cls.before)

    def test_unique_road_names_and_temple_junctions(self):
        self.assertTrue(self.changed)
        for first,title in roads.NAMES.items():
            with self.subTest(road=title):
                length=1 if first in (14501,15501) else 25
                names=[self.after["rooms"][str(v)]["name"] for v in range(first,first+length)]
                self.assertEqual(len(names),len(set(names)))
                self.assertTrue(all(n.startswith(title+" - ") or "Harbor" in n for n in names))
                anchor=first if length==1 else first+5
                self.assertIn(regional_temples.REGIONS[first][0]+" Temple",self.after["rooms"][str(anchor)]["name"])
                self.assertIn("west",self.after["rooms"][str(anchor)]["description"])

    def test_only_names_and_descriptions_change(self):
        self.assertEqual(self.before["rooms"].keys(),self.after["rooms"].keys())
        for v,r in self.before["rooms"].items():
            self.assertEqual({k:x for k,x in r.items() if k not in ("name","description")},
                             {k:x for k,x in self.after["rooms"][v].items() if k not in ("name","description")})
        for first in (36001,38001,38501):
            self.assertEqual(self.before["rooms"][str(first+24)],self.after["rooms"][str(first+24)])
        self.assertFalse(roads.plan(self.after)[1])

    def test_custom_room_title_not_overwritten(self):
        state=deepcopy(self.before)
        state["rooms"]["33003"]["name"]="Custom Merchant Camp"
        result,_=roads.plan(state)
        self.assertEqual(result["rooms"]["33003"],state["rooms"]["33003"])

if __name__=="__main__":
    unittest.main()
