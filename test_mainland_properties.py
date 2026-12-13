import unittest
from dataclasses import asdict
from world import Room, OPPOSITE_DIRECTION
import mainland_properties as properties

class MainlandPropertyTests(unittest.TestCase):
    def test_public_districts_and_idempotent_install(self):
        rooms={}
        for town,title,kind,anchors in properties.DISTRICTS:
            for v in anchors:
                rooms[str(v)]=asdict(Room(v,town+" - Existing Street","Original street."))
        registry={"mainland":{"vnum_start":20501,"vnum_end":30500,"prototype":False}}
        state={"rooms":rooms,"country_expansion_v1":{"civilian_towns_15_592":True,
                 "groups":{"mainland":{"allowed":list(map(int,rooms)),"targets":{}}},"signs":{}}}
        updated,_,changed=properties.plan(state,registry)
        self.assertTrue(changed)
        records=updated["country_expansion_v1"][properties.MARKER]
        self.assertEqual(len(records),5)
        self.assertEqual(sum(len(r["properties"]) for r in records if r["kind"]=="player_shop"),12)
        self.assertEqual(sum(len(r["properties"]) for r in records if r["kind"]=="apartment"),18)
        for rec in records:
            for v in rec["streets"]+rec["properties"]:
                room=updated["rooms"][str(v)]
                self.assertTrue(room["safe"])
                self.assertIsNone(room["owner"])
                for d,dest in room["exits"].items():
                    self.assertEqual(updated["rooms"][str(dest)]["exits"][OPPOSITE_DIRECTION[d]],v)
            for v in rec["properties"]:
                self.assertTrue(updated["rooms"][str(v)][rec["kind"]])
        self.assertFalse(properties.plan(updated,registry)[2])
        self.assertNotIn(properties.MARKER,state["country_expansion_v1"])
