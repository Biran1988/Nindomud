import random
import unittest
from copy import deepcopy
from unittest.mock import patch

import country_forest_layout
import sanctuary_wilderness as w
import summon_hideouts as h
import village_world_payload
from world import OPPOSITE_DIRECTION


class SanctuaryWildernessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = village_world_payload.load()['world']
        state, registry, _ = country_forest_layout.plan(p['world_state'], p['areas'])
        cls.initial = (state, registry, p['templates'], p['spawn_points'])

    def assert_neutral(self, state, registry):
        rooms = state['rooms']; meta = state['country_expansion_v1']
        for family, rec in meta[h.MARKER].items():
            first = h.SPECS[family][0]
            anchor, d, base = rec['anchor'], rec['direction'], rec['first']
            self.assertGreaterEqual(anchor, first+25)
            self.assertIn(anchor, meta['country_rooms'][str(first)])
            self.assertIn(rooms[str(anchor)]['biome'], w.TERRAIN.get(family, ('forest',)))
            self.assertEqual(rooms[str(anchor)]['exit_flags'][d], ['hidden'])
            self.assertEqual(rooms[str(anchor)]['exits'][d], base)
            self.assertEqual(rooms[str(base)]['exits'][OPPOSITE_DIRECTION[d]], anchor)
            self.assertFalse(any(base in g.get('allowed', []) or str(base) in g.get('targets', {}) for g in meta['groups'].values()))
            # Removing only the new entrance must make it an eligible publicly reachable candidate again.
            probe = deepcopy(state)
            del probe['rooms'][str(anchor)]['exits'][d]
            del probe['rooms'][str(anchor)]['exit_flags'][d]
            self.assertIn((anchor,d), w.candidates(probe, registry, first, family, h.HEADINGS))

    def test_fresh_and_stable(self):
        output, changed = h.plan(*self.initial, rng=random.Random(10))
        self.assertTrue(changed)
        self.assert_neutral(*output[:2])
        again, changed = h.plan(*output, rng=random.Random(20))
        self.assertFalse(changed)
        self.assertEqual(again, output)

    def test_existing_road_hideouts_relocated(self):
        def old_candidates(state, registry, first, family, headings):
            rooms=state['rooms']
            return [(v,d) for v in range(first+1, first+11) for d in headings if d not in rooms[str(v)]['exits'] and d not in rooms[str(v)].get('exit_flags',{})]
        with patch.object(w, 'candidates', side_effect=old_candidates):
            output, _ = h.plan(*self.initial, rng=random.Random(3))
        state, registry, custom, spawns = output
        meta=state['country_expansion_v1']; del meta[w.MARKER]
        old=deepcopy(meta[h.MARKER])
        new, changed = h.plan(*output, rng=random.Random(20))
        self.assertTrue(changed)
        self.assertEqual(new[1:], output[1:])
        self.assert_neutral(*new[:2])
        for family, rec in old.items():
            moved=new[0]['country_expansion_v1'][h.MARKER][family]
            self.assertEqual(moved['first'], rec['first'])
            self.assertEqual(moved['elder'], rec['elder'])
            self.assertNotIn(rec['direction'], new[0]['rooms'][str(rec['anchor'])]['exits'])
            self.assertEqual(state['rooms'][str(rec['anchor'])]['exits'][rec['direction']], rec['first'])

    def test_conflicting_builder_exit_not_overwritten(self):
        output, _ = h.plan(*self.initial, rng=random.Random(5))
        state = output[0]; meta = state['country_expansion_v1']; del meta[w.MARKER]
        rec = meta[h.MARKER]['toad']
        state['rooms'][str(rec['anchor'])]['exit_flags'][rec['direction']].append('door')
        before = deepcopy(state)
        with self.assertRaises(ValueError):
            h.plan(*output, rng=random.Random(6))
        self.assertEqual(state, before)
