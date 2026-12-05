"""Named boat stock, public inspection, abbreviated docking and rental lifetime."""
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import commands
import storage
import water_travel as ocean
import world
from models import Player

REAL_LOOK = commands.cmd_look

class BoatMarketTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        for key, value in {'DATA_DIR':temp.name,'PLAYERS_DIR':temp.name+'/players','ACCOUNTS_DIR':temp.name+'/accounts'}.items():
            p=patch.object(storage,key,value);p.start();self.addCleanup(p.stop)
        storage.ensure_dirs()
        self.p=Player('Pilot','Pilot',ryo=100000,room_vnum=918301)
        self.q=Player('Visitor','Visitor',ryo=100000,room_vnum=918301)
        self.s=self.session(self.p);self.t=self.session(self.q)
        for v,name in [(918301,'Mist Harbor'),(918302,'Northern Gulf Harbor'),(918303,'Northern Bay')]:
            world.WORLD.add_room(world.Room(v,name,'Harbor'))
            self.addCleanup(world.WORLD.rooms.pop,v,None)
        ocean.save_ports([dict(name='Mist Harbor',x=1000,z=1000,room_vnum=918301),dict(name='Northern Gulf Harbor',x=1300,z=1000,room_vnum=918302),dict(name='Northern Bay',x=1340,z=1000,room_vnum=918303)])
        p=patch.object(commands,'cmd_look');p.start();self.addCleanup(p.stop)
        p=patch('session.ACTIVE_SESSIONS',[self.s,self.t]);p.start();self.addCleanup(p.stop)
        p=patch.object(storage,'save_player',side_effect=self.save);p.start();self.addCleanup(p.stop)
    def session(self,p):
        return SimpleNamespace(player=p,send=Mock(),account=SimpleNamespace(staff_level='player'),combat_target=None,pvp_target=None,state=SimpleNamespace(name='PLAYING'),active_sessions=lambda: [self.s,self.t])
    def save(self,p):
        with open(storage.player_path(p.name),'w') as f:json.dump(p.to_dict(),f)
    def test_stock_purchase_offline_inspection(self):
        ocean.command_status(self.s,['list']);msg=self.s.send.call_args.args[0]
        for name,price,speed in ocean.MIST_STOCK:self.assertIn(name,msg)
        self.assertEqual(len(ocean._stock(self.s,ocean.ports()[0])),10)
        commands.cmd_buy(self.s,['boat','Fog','Runner'])
        self.assertEqual(self.p.boat_state['name'],'Fog Runner');self.assertEqual(self.p.ryo,86000)
        self.assertEqual(len(ocean._stock(self.t,ocean.ports()[0])),9)
        self.assertIn('Owner: Pilot','\n'.join(ocean.port_room_lines(self.t)))
        with patch('session.ACTIVE_SESSIONS',[self.t]):
            ocean.command_stat(self.t,['boat','fog']);msg=self.t.send.call_args.args[0]
            self.assertIn('Owner: Pilot',msg);self.assertIn('cruise 30',msg)
            ocean.buy_boat(self.t,['Fog Runner']);self.assertFalse(self.q.boat_state)
        ocean.command_board(self.s,[ocean._name(self.p.name, ocean.state(self.p))]);ocean.command_launch(self.s,[])
        self.assertNotIn('Fog Runner','\n'.join(ocean.port_room_lines(self.t)))
        ocean.tick_boats([self.s],1);self.assertAlmostEqual(ocean._distance(self.p.boat_state,ocean.ports()[0]),30)
        self.q.room_vnum=918302;ocean.command_status(self.t,['list']);self.assertNotIn('Fog Runner',self.t.send.call_args.args[0])
    def test_actual_room_look_shows_stock_and_owned_boats(self):
        REAL_LOOK(self.t, [])
        output = self.t.send.call_args.args[0]
        self.assertIn('Boats moored at the harbor', output)
        for name, price, speed in ocean.MIST_STOCK:
            self.assertIn(name, output)
        self.assertIn('For sale: 14,000 ryo', output)
        ocean.command_stat(self.t, ['boat', 'Fog Runner'])
        self.assertIn('Owner: Harbor stock', self.t.send.call_args.args[0])
        self.assertIn('cruise 30', self.t.send.call_args.args[0])
        ocean.buy_boat(self.s, ['Fog Runner'])
        ocean.rename_boat(self.s, ['Sea Dragon'])
        with patch('session.ACTIVE_SESSIONS', [self.t]):
            REAL_LOOK(self.t, [])
            output = self.t.send.call_args.args[0]
            self.assertIn('Sea Dragon', output)
            self.assertIn('Owner: Pilot', output)
            self.assertNotIn('Fog Runner', output)
            REAL_LOOK(self.t, ['Sea Dragon'])
            self.assertIn('Owner: Pilot', self.t.send.call_args.args[0])
            commands.cmd_examine(self.t, ['Silver Tide'])
            self.assertIn('For sale: 18,000 ryo', self.t.send.call_args.args[0])
        ocean.command_board(self.s, [ocean._name(self.p.name, ocean.state(self.p))])
        ocean.command_launch(self.s, [])
        REAL_LOOK(self.t, [])
        self.assertNotIn('Sea Dragon', self.t.send.call_args.args[0])
        self.q.room_vnum = 918302
        REAL_LOOK(self.t, [])
        self.assertIn('Basic Boat', self.t.send.call_args.args[0])
        self.assertNotIn('Silver Tide', self.t.send.call_args.args[0])

    def test_partial_and_ambiguous_dock(self):
        ocean.buy_boat(self.s);ocean.command_board(self.s,[ocean._name(self.p.name, ocean.state(self.p))]);ocean.command_launch(self.s,[])
        ocean.command_course(self.s,['1300','1000']);ocean.tick_boats([self.s],12)
        ocean.command_dock(self.s,['Northern']);self.assertIsNone(self.p.boat_state['docked']);self.assertIn('Ambiguous',self.s.send.call_args.args[0])
        ocean.command_dock(self.s,['Gulf']);self.assertEqual(self.p.boat_state['docked'],'Northern Gulf Harbor')
    def test_rental_arrival_preserves_owned_boat(self):
        ocean.buy_boat(self.s,['Silver Tide']);owned=self.p.boat_state.copy()
        ocean.command_status(self.s,['rent']);room=ocean.boat_room_vnum(self.p)
        self.assertTrue(ocean.is_aboard(self.p));self.assertEqual(ocean._speed(ocean.state(self.p)),5)
        self.assertEqual(self.p.ryo,81500);self.assertIn('Public rental','\n'.join(ocean.port_room_lines(self.t)))
        ocean.command_launch(self.s,[]);ocean.command_course(self.s,['1300','1000'])
        ocean.tick_boats([self.s],5);self.assertEqual(ocean.state(self.p)['x'],1025)
        # Reconnect/save representation retains active rental.
        loaded=Player.from_dict(self.p.to_dict());self.assertEqual(ocean.boat_room_vnum(loaded),room)
        ocean.tick_boats([self.s],55);self.assertEqual(self.p.room_vnum,918302)
        self.assertEqual(self.p.boat_state,owned);self.assertIsNone(world.WORLD.get(room))
        self.assertIn('disappears',self.s.send.call_args.args[0])
    def test_rental_manual_dock_and_cancel(self):
        ocean.rent_boat(self.s);room=ocean.boat_room_vnum(self.p)
        ocean.command_disembark(self.s,[]);self.assertEqual(self.p.room_vnum,918301);self.assertIsNone(world.WORLD.get(room))
        ocean.rent_boat(self.s);ocean.command_launch(self.s,[]);ocean.command_course(self.s,['1260','1000']);ocean.tick_boats([self.s],51)
        ocean.command_dock(self.s,['Gulf']);self.assertEqual(self.p.room_vnum,918302);self.assertFalse(self.p.boat_state)
    def test_custom_name_remote_berth_and_paid_recovery(self):
        ocean.buy_boat(self.s,['Fog Runner'])
        ocean.command_status(self.s,['name','Sea','Dragon'])
        self.assertEqual(self.p.boat_state['name'],'Sea Dragon')
        self.assertEqual(self.p.boat_state['stock_id'],'Fog Runner')
        self.assertEqual(ocean._speed(self.p.boat_state),30)
        self.assertIn('Sea Dragon','\n'.join(ocean.port_room_lines(self.t)))
        with patch('session.ACTIVE_SESSIONS',[self.t]):
            ocean.command_stat(self.t,['boat','Sea Dragon'])
            self.assertIn('Owner: Pilot',self.t.send.call_args.args[0])
        self.p.room_vnum=918302
        before=self.p.boat_state.copy(); balance=self.p.ryo
        ocean.command_board(self.s,[ocean._name(self.p.name, ocean.state(self.p))])
        self.assertEqual(self.p.room_vnum,918302)
        self.assertEqual(self.p.boat_state,before)
        self.assertEqual(self.p.ryo,balance)
        self.assertIn('Mist Harbor',self.s.send.call_args.args[0])
        self.assertIn('Sea Dragon','\n'.join(ocean.port_room_lines(self.t)))
        ocean.command_status(self.s,['recover'])
        self.assertEqual(self.p.ryo,balance-1000)
        self.assertEqual(self.p.room_vnum,918302)
        self.assertEqual(self.p.boat_state['docked'],'Northern Gulf Harbor')
        self.assertEqual((self.p.boat_state['x'],self.p.boat_state['z']),(1300,1000))
        self.assertNotIn('Sea Dragon','\n'.join(ocean.port_room_lines(self.t)))
        self.q.room_vnum=918302
        self.assertIn('Sea Dragon','\n'.join(ocean.port_room_lines(self.t)))
        ocean.command_status(self.s,['return'])
        self.assertEqual(self.p.ryo,balance-1000)
        ocean.command_board(self.s,[ocean._name(self.p.name, ocean.state(self.p))]);self.assertTrue(ocean.is_aboard(self.p))
        self.assertEqual(Player.from_dict(self.p.to_dict()).boat_state['name'],'Sea Dragon')
    def test_recovery_guards_and_rental_trip_to_owned_boat(self):
        ocean.buy_boat(self.s,['Silver Tide'])
        ocean.command_status(self.s,['name','&Rbad']);self.assertEqual(self.p.boat_state['name'],'Silver Tide')
        self.p.room_vnum=918302;self.p.ryo=999
        ocean.recover_boat(self.s);self.assertEqual(self.p.ryo,999)
        self.assertEqual(self.p.boat_state['docked'],'Mist Harbor')
        self.p.ryo=5000;self.p.room_vnum=123
        ocean.recover_boat(self.s);self.assertEqual(self.p.ryo,5000)
        self.p.room_vnum=918302
        ocean.rent_boat(self.s);ocean.recover_boat(self.s)
        ocean.rename_boat(self.s,['Wrong Name'])
        self.assertEqual(self.p.boat_state['name'],'Silver Tide')
        ocean.command_launch(self.s,[]);ocean.command_course(self.s,['1000','1000'])
        ocean.tick_boats([self.s],60)
        self.assertEqual(self.p.room_vnum,918301);self.assertNotIn('rental',self.p.boat_state)
        self.assertEqual(self.p.ryo,4500)
        ocean.command_board(self.s,[ocean._name(self.p.name, ocean.state(self.p))]);self.assertTrue(ocean.is_aboard(self.p))
        ocean.command_launch(self.s,[]);self.p.room_vnum=918302
        ocean.recover_boat(self.s);self.assertEqual(self.p.ryo,3500)
        self.assertEqual(self.p.boat_state['docked'],'Northern Gulf Harbor')
        self.assertIsNone(self.p.boat_state['course'])

    def _moving_boat(self):
        ocean.buy_boat(self.s, ['Fog Runner'])
        ocean.command_board(self.s, ['Fog Runner'])
        ocean.command_launch(self.s, [])
        ocean.command_course(self.s, ['1600','1000'])
        ocean.tick_boats([self.s], 1)
        self.assertIsNotNone(self.p.boat_state['course'])
        return ocean.boat_room_vnum(self.p)

    def test_recover_empty_moving_boat_cancels_course(self):
        room = self._moving_boat()
        self.p.room_vnum = 918302
        self.p.afk = True
        balance = self.p.ryo
        ocean.command_status(self.s, ['return'])
        self.assertEqual(self.p.ryo, balance - 1000)
        self.assertEqual(self.p.room_vnum, 918302)
        self.assertEqual(self.p.boat_state['docked'], 'Northern Gulf Harbor')
        self.assertEqual((self.p.boat_state['x'], self.p.boat_state['z']), (1300,1000))
        self.assertIsNone(self.p.boat_state['course'])
        ocean.tick_boats([self.s], 5)
        self.assertEqual(self.p.boat_state['x'], 1300)
        ocean.command_board(self.s, ['Fog Runner'])
        self.assertEqual(self.p.room_vnum, room)

    def test_recovery_refuses_online_afk_linkdead_and_offline_occupants(self):
        room = self._moving_boat()
        self.p.room_vnum = 918302
        self.q.room_vnum = room
        self.q.afk = True
        balance, original = self.p.ryo, self.p.boat_state.copy()
        for mode in ('PLAYING', 'LINKDEAD'):
            self.t.state.name = mode
            ocean.recover_boat(self.s)
            self.assertIn('someone is aboard', self.s.send.call_args.args[0])
            self.assertEqual(self.p.ryo, balance)
            self.assertEqual(self.p.boat_state, original)
            self.assertEqual(self.q.room_vnum, room)
        self.save(self.q)
        with patch('session.ACTIVE_SESSIONS', [self.s]):
            ocean.recover_boat(self.s)
            self.assertIn('someone is aboard', self.s.send.call_args.args[0])
            self.assertEqual(self.p.ryo, balance)
            self.assertEqual(self.p.boat_state, original)
        # A stale disk position must not override a live occupant who left.
        self.q.room_vnum = 918301
        ocean.recover_boat(self.s)
        self.assertEqual(self.p.ryo, balance-1000)

    def test_anki_blocked_for_owner_guest_and_rental(self):
        ocean.buy_boat(self.s, ['Fog Runner'])
        ocean.command_board(self.s, ['Fog Runner'])
        room = self.p.room_vnum
        self.q.room_vnum = room
        for actor in (self.s,self.t):
            commands.cmd_anki(actor, [])
            self.assertEqual(actor.player.room_vnum, room)
            self.assertNotIn('anki', actor.player.cooldowns)
            self.assertIn('aboard a boat', actor.send.call_args.args[0])
        ocean.command_launch(self.s, [])
        commands.cmd_anki(self.s, [])
        self.assertEqual(self.p.room_vnum, room)
        self.assertNotIn('anki', self.p.cooldowns)
        self.q.room_vnum = 918302
        ocean.rent_boat(self.t)
        rental_room = self.q.room_vnum
        commands.cmd_anki(self.t, [])
        self.assertEqual(self.q.room_vnum, rental_room)
        self.assertNotIn('anki', self.q.cooldowns)

    def test_recovery_save_failure_rolls_back_course_and_fee(self):
        import copy
        self._moving_boat()
        self.p.room_vnum = 918302
        original = copy.deepcopy(self.p.boat_state)
        balance = self.p.ryo
        with patch.object(storage, 'save_player', side_effect=OSError('disk full')):
            ocean.recover_boat(self.s)
        self.assertEqual(self.p.ryo, balance)
        self.assertEqual(self.p.boat_state, original)

    def test_named_board_and_sale(self):
        ocean.buy_boat(self.s, ['Fog Runner'])
        self.assertEqual(self.p.boat_state['purchase_price'], 14000)
        ocean.rename_boat(self.s, ['Sea Dragon'])
        ocean.command_board(self.s, ['boat'])
        self.assertFalse(ocean.is_aboard(self.p))
        ocean.command_board(self.t, ['Sea Dragon'])
        self.assertFalse(ocean.is_aboard(self.q))
        ocean.command_board(self.s, ['Silver Tide'])
        self.assertFalse(ocean.is_aboard(self.p))
        ocean.command_board(self.s, ['Sea', 'Dra'])
        self.assertTrue(ocean.is_aboard(self.p))
        commands.cmd_sell(self.s, ['boat'])
        self.assertEqual(self.p.ryo, 86000)
        ocean.command_disembark(self.s, [])
        self.p.room_vnum = 918302
        commands.cmd_sell(self.s, ['boat'])
        self.assertEqual(self.p.ryo, 86000)
        self.assertEqual(self.p.boat_state['docked'], 'Mist Harbor')
        self.p.room_vnum = 918301
        vnum = ocean.boat_room_vnum(self.p)
        commands.cmd_sell(self.s, ['boat', 'Sea', 'Dragon'])
        self.assertEqual(self.p.ryo, 97200)
        self.assertEqual(self.p.boat_state, {})
        self.assertIsNone(world.WORLD.get(vnum))
        REAL_LOOK(self.t, [])
        self.assertNotIn('Sea Dragon', self.t.send.call_args.args[0])
        self.assertIn('Fog Runner', self.t.send.call_args.args[0])
        self.assertEqual(len(ocean._stock(self.t, ocean.ports()[0])), 10)
        commands.cmd_sell(self.s, ['boat'])
        self.assertEqual(self.p.ryo, 97200)
        with open(storage.player_path(self.p.name)) as handle:
            saved = json.load(handle)
        self.assertEqual(saved['boat_state'], {})
        self.assertEqual(saved['ryo'], 97200)

    def test_legacy_sale_price_and_rental_rejection(self):
        ocean.buy_boat(self.s, ['Mizukage\'s Trident'])
        self.p.boat_state.pop('purchase_price')
        ocean.rename_boat(self.s, ['Cheap Boat'])
        ocean.rent_boat(self.s)
        ocean.sell_boat(self.s)
        self.assertEqual(self.p.ryo, 9500)
        ocean.command_disembark(self.s, [])
        ocean.command_status(self.s, ['sell'])
        self.assertEqual(self.p.ryo, 81500)
        self.assertFalse(self.p.boat_state)
        self.p.room_vnum = 918302
        ocean.buy_boat(self.s)
        self.p.boat_state.pop('purchase_price')
        ocean.sell_boat(self.s)
        self.assertEqual(self.p.ryo, 79500)

    def test_sale_rollback_on_save_failure(self):
        ocean.buy_boat(self.s, ['Fog Runner'])
        old = self.p.boat_state.copy()
        with patch.object(storage, 'save_player', side_effect=OSError('disk full')):
            ocean.sell_boat(self.s)
        self.assertEqual(self.p.boat_state, old)
        self.assertEqual(self.p.ryo, 86000)
        self.assertIn('could not be saved', self.s.send.call_args.args[0])

if __name__=='__main__':unittest.main()
