import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import ocean_expansion as expansion
import water_travel as ocean
import storage
import world
from models import Player

class OceanExpansionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(storage, 'DATA_DIR', temp.name))
        self.enterContext(patch.object(storage, 'ensure_dirs'))
        self.enterContext(patch.object(storage, 'save_player'))
        self.p = Player('Pilot', 'Pilot', room_vnum=123, ryo=90000)
        self.p.boat_state = dict(owned=True, name='Pilot', x=6000, z=6000, cruise_speed=25, discovered=[])
        self.s = SimpleNamespace(player=self.p, send=Mock(), state=SimpleNamespace(name='PLAYING'), account=SimpleNamespace(staff_level='player'))
        self.addCleanup(lambda: world.WORLD.rooms.pop(ocean.boat_room_vnum(self.p), None))

    def test_island_cleanup_and_restart(self):
        island = expansion.new_island(self.p.boat_state, [])
        v = island['room_vnum']
        self.addCleanup(lambda: [world.WORLD.rooms.pop(i, None) for i in range(v, v+3)])
        self.assertEqual(world.WORLD.get(v).exits['north'], v+1)
        self.assertIn(island, ocean.ports())
        ocean.save_ports(ocean.ports())
        self.assertEqual(len(ocean.ports()), 1)
        for i in range(v, v+3):
            world.WORLD.rooms.pop(i)
        expansion.temporary_ports()
        self.assertIsNotNone(world.WORLD.get(v+2))
        expansion.visit(self.s, island)
        self.p.room_vnum = v+1
        with patch.object(storage, 'all_players', return_value=[self.p]):
            expansion.cleanup([])
            self.assertIsNotNone(world.WORLD.get(v))
            self.p.room_vnum = 123
            expansion.cleanup([])
        self.assertIsNone(world.WORLD.get(v))
        self.assertEqual(ocean.ports(), [])
        self.assertEqual(len(self.p.captain_log), 1)

    def test_upgrade_and_stats(self):
        self.p.boat_state['docked'] = 'Port'
        port = dict(name='Port', x=0, z=0, room_vnum=123)
        with patch.object(ocean, '_current_port', return_value=port):
            expansion.upgrade(self.s, ['buy'])
        self.assertEqual(self.p.ryo, 65000)
        self.assertEqual(ocean._speed(self.p.boat_state), 35)
        with patch('areas.find_area_for_vnum', return_value=SimpleNamespace(name='Region', prototype=False)):
            expansion.record_area(self.p)
            expansion.record_area(self.p)
        mob = SimpleNamespace(template_vnum=88, name='Boss')
        expansion.record_boss(self.p, mob, {'leveling_balance': (250, 100, 100)})
        expansion.record_boss(self.p, mob, {})
        saved = Player.from_dict(self.p.to_dict())
        self.assertEqual(saved.discovered_areas, ['Region'])
        self.assertEqual(saved.boss_kills['88']['count'], 1)
        expansion.playerstats(self.s, ['Pilot'])
        self.assertIn('Only the primary Implementor', self.s.send.call_args.args[0])
