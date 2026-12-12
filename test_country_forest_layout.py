import unittest
from collections import deque
from country_forest_layout import REGIONS, MARKER, forest_plan, plan
from world import OPPOSITE_DIRECTION

class CountryForestRedesignTests(unittest.TestCase):
    def test_mockup_has_westward_spine_and_five_short_branches(self):
        edges,labels=forest_plan(list(range(1,18)),17)
        self.assertEqual([e for e in edges if e[1]=="west"],
                         [(v,"west",v+1) for v in range(1,7)])
        self.assertEqual(len(edges),16)
        self.assertEqual(labels[17],"Fishing Clearing")
        self.assertEqual(sum(v=="Side Trail" for v in labels.values()),5)

    def test_all_thirteen_commissioned_countries(self):
        import village_world_payload
        world=village_world_payload.load()["world"]
        before=world["world_state"]
        state,areas,changed=plan(before,world["areas"])
        self.assertTrue(changed)
        self.assertTrue(state[MARKER])
        self.assertTrue(set(before["rooms"]).issubset(state["rooms"]))
        for first,(forest,water,theme,biome) in REGIONS.items():
            with self.subTest(country=theme):
                key=str(first)
                rooms=state["rooms"]
                anchor=first+(7 if first==37501 else 3)
                root=rooms[str(anchor)]["exits"]["west"]
                self.assertEqual(rooms[str(root)]["exits"]["east"],anchor)
                ids={v for v in state["country_expansion_v1"]["country_rooms"][key]
                     if rooms[str(v)]["name"].startswith(theme+" - ")}
                self.assertGreaterEqual(len(ids),17)
                seen={root};q=deque([root]);edges=0
                while q:
                    v=q.popleft()
                    r=rooms[str(v)]
                    self.assertTrue(r["enabled"])
                    self.assertNotIn("prototype",r["flags"])
                    for d,t in r["exits"].items():
                        self.assertEqual(rooms[str(t)]["exits"][OPPOSITE_DIRECTION[d]],v)
                        if t in ids:
                            edges+=1
                            if t not in seen:
                                seen.add(t);q.append(t)
                self.assertEqual(seen,ids)
                self.assertEqual(edges//2,len(ids)-1)
                self.assertEqual(sum(rooms[str(v)]["biome"]==biome for v in ids),1)
                self.assertFalse(next(a for a in areas.values() if a["vnum_start"]==first)["prototype"])
                for v in range(first,first+25):
                    for d,t in before["rooms"][str(v)]["exits"].items():
                        if t not in ids:
                            self.assertEqual(rooms[str(v)]["exits"][d],t)
        self.assertFalse(plan(state,areas)[2])
        # A 15.587 autosave could have omitted the old migration flag.
        state.pop(MARKER)
        state["country_expansion_v1"].pop(MARKER,None)
        recovered,_,changed=plan(state,areas)
        self.assertTrue(changed)
        self.assertEqual(recovered["rooms"],state["rooms"])
        self.assertTrue(recovered["country_expansion_v1"][MARKER])

if __name__=="__main__":
    unittest.main()
