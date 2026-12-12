import unittest
from copy import deepcopy
import mainland_road_names as n
import village_world_payload

class MainlandRoadNamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=village_world_payload.load()["world"]["world_state"]
        cls.after,cls.count=n.plan(cls.before)

    def test_all_retained_highways_renamed_without_topology_changes(self):
        retained=set(self.before["country_expansion_v1"]["retained"])
        self.assertEqual(self.count,len(retained))
        names=[self.after["rooms"][str(v)]["name"] for v in retained]
        self.assertEqual(len(names),len(set(names)))
        self.assertEqual(set(self.before["rooms"]),set(self.after["rooms"]))
        for key,r in self.before["rooms"].items():
            new=self.after["rooms"][key]
            if int(key) not in retained:
                self.assertEqual(r,new)
            else:
                self.assertTrue(n.known_name(int(key),new["name"]))
                self.assertEqual({k:x for k,x in r.items() if k not in ("name","description")},
                                 {k:x for k,x in new.items() if k not in ("name","description")})
        self.assertEqual(n.plan(self.after)[1],0)

    def test_custom_road_titles_and_hidden_exits(self):
        state=deepcopy(self.before)
        state["rooms"]["20502"]["name"]="Custom Junction"
        state["rooms"]["20501"]["exit_flags"]["north"]=["hidden"]
        output,_=n.plan(state)
        self.assertEqual(output["rooms"]["20502"],state["rooms"]["20502"])
        self.assertNotIn("north to",output["rooms"]["20501"]["description"])

if __name__=="__main__":
    unittest.main()
