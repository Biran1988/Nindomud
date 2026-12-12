"""Regression coverage for the post-compression missing-road report."""
from copy import deepcopy
import unittest
from test_country_runtime import LiveCountryInstallTests


class ShortenedRoadRecoveryTests(LiveCountryInstallTests):
    def test_recover_empty_highway_and_country_borders(self):
        import shortened_road_recovery as recovery
        import areas
        from world import OPPOSITE_DIRECTION
        self.runtime.install_or_restore()
        saved = self.storage.load_world_state()
        meta = deepcopy(saved[self.runtime.META_KEY])
        rooms = self.world.WORLD.rooms
        expected = set(meta['retained'])
        for v in expected:
            rooms.pop(v)
            saved['rooms'].pop(str(v))
        for country in self.layout.COUNTRIES:
            if country.hub:
                last = country.first + 24
                direction = meta['country_border_directions'][str(last)]
                rooms[last].exits.pop(direction)
                saved['rooms'][str(last)]['exits'].pop(direction)
        self.storage.save_world_state(saved)
        self.assertGreater(recovery.restore(meta), 1146)
        self.assertEqual(set(meta['retained']) & set(rooms), expected)
        self.assertFalse(set(meta['removed']) & set(rooms))
        for country in self.layout.COUNTRIES:
            if country.hub:
                last = country.first + 24
                hub = self.hubs[country.hub]
                direction = meta['country_border_directions'][str(last)]
                self.assertEqual(rooms[last].exits[direction], hub)
                self.assertEqual(rooms[hub].exits[OPPOSITE_DIRECTION[direction]], last)
        self.assertEqual(self.hubs['leaf_gate'], 20501)
        self.assertIn(20501, rooms[33025].exits.values())
        self.assertEqual(self.storage.load_world_state()['custom'], {'preserve': True})
        self.assertEqual(self.player_file.read_bytes(), self.original_player)
        self.assertEqual(recovery.restore(meta), 0)
        self.assertGreater(areas.activate_all_existing_once(), 0)
        self.assertTrue(all(not a['prototype'] for a in self.storage.load_areas().values()))
        areas.set_prototype('Unrelated', True)
        self.assertEqual(areas.activate_all_existing_once(), 0)
        self.assertTrue(self.storage.load_areas()['unrelated']['prototype'])

    def test_preserve_custom_conflicting_exit(self):
        import shortened_road_recovery as recovery
        self.runtime.install_or_restore()
        saved = self.storage.load_world_state()
        meta = saved[self.runtime.META_KEY]
        road = self.world.WORLD.rooms[20501]
        direction = next(d for d, v in road.exits.items() if v in meta['retained'])
        road.exits[direction] = 39999
        with self.assertRaises(self.runtime.ExpansionError):
            recovery.restore(meta)
        self.assertEqual(road.exits[direction], 39999)
        self.assertEqual(self.storage.load_world_state(), saved)


if __name__ == '__main__':
    unittest.main()
