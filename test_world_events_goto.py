import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import bridge_events as bridge
import combat
import commands
import data_tailed_beasts
import mainland_roads
from models import Player
import storage
import tailed_beasts
import tracking
import wild_beasts
import world


class EventTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = tmp.name
        for obj, key, val in [(storage,'DATA_DIR',root),(storage,'PLAYERS_DIR',root+'/players'),
                              (storage,'ACCOUNTS_DIR',root+'/accounts'),(world.WORLD,'rooms',{}),
                              (combat,'MOBS_BY_ROOM',{}),(combat,'MOB_TEMPLATES',{}),
                              (bridge,'_state',None),(bridge,'_path',None)]:
            mock = patch.object(obj,key,val)
            mock.start()
            self.addCleanup(mock.stop)
        self.rooms = world.WORLD.rooms
        self.s = NS(player=Player('Tester','Tester'), send=Mock(), active_sessions=lambda:[],
                    account=NS(staff_level='implementor'))
        self.broadcast = Mock()

    def close_bridge(self):
        for n in (24002,24003,24004):
            self.rooms[n] = world.Room(n, 'Kannabi Bridge - Bridge Span' if n==24003 else 'Bank', 'River')
        world.WORLD.link(24002,'north',24003)
        world.WORLD.link(24003,'north',24004)
        bridge.tick(self.broadcast,0)
        with patch('random.random',return_value=0), patch('weather.CURRENT_WEATHER','storm'):
            bridge.tick(self.broadcast,bridge.INTERVAL)
        self.assertIn('storm damage',bridge.status())
        self.s.player.room_vnum = 24002

    def test_shared_repairs(self):
        self.close_bridge()
        self.assertFalse(tracking._room_exits_are_passable(self.rooms[24002],'north'))
        self.assertTrue(tracking._room_exits_are_passable(self.rooms[24003],'south'))
        p = self.s.player
        p.inventory = ['A Birch Branch']*5 + ['a backpack']
        p.backpack_contents = {'5':['a kunai']}
        r,m = p.ryo,p.mission_points
        commands.cmd_give(self.s,['birch','5','crew'])
        self.assertEqual(p.ryo-r,1000)
        self.assertEqual(p.mission_points-m,2)
        self.assertEqual(p.backpack_contents,{'0':['a kunai']})
        self.assertIn("a Bridgewright's Commendation",p.inventory)
        bridge.load()
        self.assertIn('10/40',bridge.status())
        self.s.player = Player('Other','Other')
        self.s.player.room_vnum = 24004
        self.s.player.inventory = ['an ancient heartwood log']*4
        with patch('commands._broadcast_globally') as notice:
            bridge.command(self.s,['give','all'])
            notice.assert_called_once()
        self.assertEqual(self.s.player.inventory.count('an ancient heartwood log'),1)
        bridge.load()
        self.assertFalse(bridge.blocked(24003))
        self.assertFalse(bridge.crew(24002))

    def test_failed_delivery(self):
        self.close_bridge()
        p = self.s.player
        p.inventory = ['a bundle of kindling']
        with patch('storage.save_player',side_effect=OSError),self.assertLogs(level='ERROR'):
            bridge.command(self.s,['give','wood'])
        bridge.load()
        self.assertEqual(p.inventory,['a bundle of kindling'])
        self.assertEqual(bridge._state['progress'],0)

    def test_release(self):
        tailed_beasts.register_all_beast_templates(combat)
        self.rooms.update(mainland_roads.build_rooms()[0])
        for n, name in [(27602,'Turtle Island - Coast'),(28402,'Tengu Island - Hill'),(1,'Whirlpool')]:
            self.rooms[n]=world.Room(n,name,'Wilds')
        self.rooms[20501].safe=True
        pools=list(wild_beasts.regions(self.rooms))
        self.assertEqual([len(ids) for ids,w in pools][1:],[1,1])
        self.assertNotIn(20501,pools[0][0])
        self.assertTrue(all(1 not in ids for ids,w in pools))
        beasts=data_tailed_beasts.TAILED_BEASTS
        saved=[NS(jinchuriki_beast_key=b['key']) for b in beasts[:-2]]
        self.s.player.jinchuriki_beast_key=beasts[-2]['key']
        with patch('random.randrange',return_value=0),patch('storage.all_players',return_value=saved):
            mob=wild_beasts.tick([self.s],self.broadcast,0)
            self.assertEqual(mob.tailed_beast_key,beasts[-1]['key'])
            self.assertFalse(mob.respawns)
            self.assertIn(mob.room_vnum,mob.wild_region)
            self.assertFalse(wild_beasts.claim_roll(60))
            self.assertIsNone(wild_beasts.tick([],self.broadcast,86400))
        self.broadcast.assert_called_once()

    def test_missed_roll_stays_consumed(self):
        with patch('random.randrange',side_effect=[10,2]) as rng:
            wild_beasts.tick([],self.broadcast,0)
            wild_beasts.tick([],self.broadcast,600)
            wild_beasts.tick([],self.broadcast,650)
            self.assertEqual(rng.call_count,2)
            rng.assert_called_with(7)
        self.broadcast.assert_not_called()

    def test_goto(self):
        for n in (1,2,3):
            self.rooms[n]=world.Room(n,'Test','Test')
        combat.MOBS_BY_ROOM[1]=[NS(name='Haku',health=0,room_vnum=1)]
        for n in (2,3):
            combat.MOBS_BY_ROOM[n]=[NS(name='Haku the guard',health=5,room_vnum=n)]
        self.s.active_sessions=lambda:[NS(player=NS(name='Haku',room_vnum=1))]
        with patch('commands.cmd_look'),patch('commands._fire_enter_triggers'):
            for args, n in [(['Haku'],1),(['mob','haku'],2),(['2.haku'],3),(['mob','3.haku'],3),(['1'],1)]:
                commands.cmd_goto(self.s,args)
                self.assertEqual(self.s.player.room_vnum,n)
            with patch('olc._require_assigned_vnum',return_value=False):
                commands.cmd_goto(self.s,['2.haku'])
                self.assertEqual(self.s.player.room_vnum,1)

    def test_live_chop_and_delivery(self):
        import content
        from test_gathering_live_commands import GatheringCommandIntegrationTests
        content._register_shared_items()
        self.close_bridge()
        session, out = GatheringCommandIntegrationTests()._fresh_player()
        session.player.room_vnum = 24002
        self.rooms[24002].biome = 'forest'
        session.player.inventory = ['A Copper Axe']
        session.handle_line('hold axe')
        with patch('lumberjack.attempt_chop',return_value={'failed':False,'name':'a birch branch','xp':8}):
            session.handle_line('chop')
        self.assertIn('A Birch Branch',session.player.inventory, out)
        session.handle_line('north')
        self.assertEqual(session.player.room_vnum,24002)
        session.handle_line('give birch crew')
        self.assertNotIn('A Birch Branch',session.player.inventory)
        self.assertEqual(bridge._state['progress'],2)
        self.assertIn('bridge out',str(commands._format_exits(self.rooms[24002])))

    def test_no_ineligible_fallback(self):
        tailed_beasts.register_all_beast_templates(combat)
        self.rooms[1] = world.Room(1,'Whirlpool','Village')
        with patch('random.randrange',return_value=0):
            self.assertIsNone(wild_beasts.tick([],self.broadcast,0))
        self.broadcast.assert_not_called()
