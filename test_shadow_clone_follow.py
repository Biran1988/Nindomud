"""Regression coverage for owner movement and independent working/scouting clones."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import combat
import session


class ShadowCloneFollowTests(unittest.TestCase):
    def test_follow_hook_moves_only_living_local_owned_combat_clones(self):
        owner = SimpleNamespace(name="Owner")
        def clone(name="Owner", room=101, hp=25, element="none"):
            return SimpleNamespace(shadow_clone_owner=name, room_vnum=room,
                                   health=hp, clone_element=element,
                                   summon_owner=None)
        normal = clone()
        elemental = clone(element="water")
        controlled = clone(element="earth")
        dead = clone(hp=0)
        other = clone(name="Other")
        distant = clone(room=103)
        npc = clone(name=None)
        room_mobs = {101: [normal, elemental, controlled, dead, other, npc],
                     103: [distant]}
        worker = SimpleNamespace(room_vnum=101)
        owner.advanced_shadow_clone = worker
        with patch.object(combat, "MOBS_BY_ROOM", room_mobs), \
             patch.object(session, "ACTIVE_SESSIONS", [SimpleNamespace(controlled_clone=controlled)]), \
             patch.object(combat, "active_summon", return_value=None):
            combat.follow_owner_summon(owner, 101, 102)
            self.assertEqual([id(m) for m in room_mobs[102]], [id(normal), id(elemental)])
            self.assertEqual((normal.room_vnum, elemental.room_vnum), (102, 102))
            self.assertEqual([id(m) for m in room_mobs[101]],
                             [id(controlled), id(dead), id(other), id(npc)])
            self.assertEqual(distant.room_vnum, 103)
            self.assertEqual(worker.room_vnum, 101)
            combat.follow_owner_summon(owner, 102, 102)
            self.assertEqual(len(room_mobs[102]), 2)
            combat.follow_owner_summon(owner, 102, 104)
            self.assertEqual([id(m) for m in room_mobs[104]], [id(normal), id(elemental)])
            self.assertEqual(room_mobs[102], [])


if __name__ == "__main__":
    unittest.main()
