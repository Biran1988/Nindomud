"""Ocean travel regression checks for ports, roomless map and boundary turns."""
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import commands
import storage
import water_travel as ocean
import world
from models import Player


class BoatNavigationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p = patch.object(storage, "DATA_DIR", temp.name)
        p.start()
        self.addCleanup(p.stop)
        save = patch.object(storage, "save_player")
        save.start()
        self.addCleanup(save.stop)
        self.player = Player("WaterPilot", "WaterPilot", ryo=90000, room_vnum=918211)
        self.session = SimpleNamespace(player=self.player, send=Mock(),
                                       account=SimpleNamespace(staff_level="admin"),
                                       combat_target=None, pvp_target=None,
                                       state=SimpleNamespace(name="PLAYING"))
        self.room = world.Room(918211, "Test Harbor", "A shoreline")
        world.WORLD.add_room(self.room)
        self.addCleanup(lambda: world.WORLD.rooms.pop(918211, None))
        self.addCleanup(lambda: world.WORLD.rooms.pop(ocean.boat_room_vnum(self.player), None))

    def test_10000_ryo_purchase_and_insufficient_funds(self):
        ocean.command_setport(self.session, ["10", "10", "Budget", "Harbor"])
        self.assertEqual(ocean.BOAT_PRICE_RYO, 10_000)
        self.player.ryo = 9_999
        ocean.buy_boat(self.session)
        self.assertFalse(ocean.state(self.player).get("owned"))
        self.assertEqual(self.player.ryo, 9_999)
        self.assertTrue(any("10,000" in str(call)
                            for call in self.session.send.call_args_list))
        self.player.ryo = 10_000
        ocean.buy_boat(self.session)
        self.assertTrue(self.player.boat_state["owned"])
        self.assertEqual(self.player.ryo, 0)

    def test_ownership_room_course_and_bounds(self):
        ocean.command_setport(self.session, ["19980", "19980", "Test", "Harbor"])
        ocean.buy_boat(self.session)
        self.assertTrue(self.player.boat_state["owned"])
        self.assertEqual(self.player.ryo, 90000 - ocean.BOAT_PRICE_RYO)
        with patch.object(commands, "cmd_look"):
            ocean.command_board(self.session, [ocean._name(self.player.name, ocean.state(self.player))])
        self.assertTrue(ocean.is_aboard(self.player))
        room = world.WORLD.get(ocean.boat_room_vnum(self.player))
        self.assertEqual(room.name, "WaterPilot's Boat - Helm")
        self.assertFalse(room.exits)
        ocean.command_launch(self.session, [])
        ocean.command_course(self.session, ["20000", "20000"])
        ocean.tick_boats([self.session], 2)
        self.assertEqual(self.player.boat_state["course"], [19500, 19500])
        ocean.tick_boats([self.session], 1)
        self.assertLess(self.player.boat_state["x"], 20000)
        ocean.command_course(self.session, ["20001", "100"])
        self.assertEqual(self.player.boat_state["course"], [19500, 19500])

    def test_port_discovery_and_docking_range(self):
        ocean.command_setport(self.session, ["10", "10", "First", "Harbor"])
        ocean.command_setport(self.session, ["90", "10", "Nearby", "Dock"])
        ocean.buy_boat(self.session)
        with patch.object(commands, "cmd_look"):
            ocean.command_board(self.session, [ocean._name(self.player.name, ocean.state(self.player))])
        ocean.command_dock(self.session, [])
        self.assertIn("Nearby Dock", self.player.boat_state["discovered"])
        ocean.command_dock(self.session, ["Nearby", "Dock"])
        self.assertEqual(self.player.boat_state["docked"], "First Harbor")
        ocean.command_launch(self.session, [])
        ocean.command_course(self.session, ["50", "10"])
        ocean.tick_boats([self.session], 2)
        ocean.command_dock(self.session, ["Nearby", "Dock"])
        self.assertEqual(self.player.boat_state["docked"], "Nearby Dock")
        with patch.object(commands, "cmd_look"):
            ocean.command_disembark(self.session, [])
        self.assertEqual(self.player.room_vnum, 918211)
        saved = Player.from_dict(self.player.to_dict())
        self.assertEqual(saved.boat_state["discovered"], self.player.boat_state["discovered"])

    def test_launch_and_contextual_leave(self):
        ocean.command_setport(self.session, ["9000", "8000", "Test", "Harbor"])
        ocean.buy_boat(self.session)
        with patch.object(commands, "cmd_look"):
            ocean.command_board(self.session, [ocean._name(self.player.name, ocean.state(self.player))])
            ocean.command_course(self.session, ["15000", "9000"])
            self.assertIsNone(self.player.boat_state["course"])
            commands.COMMANDS["leave"](self.session, [])
            self.assertEqual(self.player.room_vnum, self.room.vnum)
            ocean.command_board(self.session, [ocean._name(self.player.name, ocean.state(self.player))])
            commands.COMMANDS["launch"](self.session, [])
            self.assertIsNone(self.player.boat_state["docked"])
            self.assertIsNotNone(self.player.boat_state["course"])
            ocean.tick_boats([self.session], 3)
            self.assertAlmostEqual(ocean._distance(self.player.boat_state, ocean.ports()[0]), 75)
            self.assertIsNone(self.player.boat_state["course"])
            commands.COMMANDS["leave"](self.session, [])
            self.assertTrue(ocean.is_aboard(self.player))
            ocean.command_course(self.session, ["9000", "8000"])
            ocean.tick_boats([self.session], 3)
            ocean.command_dock(self.session, ["Test", "Harbor"])
            commands.COMMANDS["leave"](self.session, ["boat"])
            self.assertEqual(self.player.room_vnum, self.room.vnum)
        with patch.object(commands, "cmd_leave_exam") as exam:
            commands.COMMANDS["leave"](self.session, ["confirm"])
            exam.assert_called_once_with(self.session, ["confirm"])

    def test_progress_stat_and_automatic_port_alerts(self):
        ocean.command_setport(self.session, ["1000", "1000", "Origin"])
        ocean.command_setport(self.session, ["1300", "1000", "Destination"])
        ocean.buy_boat(self.session)
        with patch.object(commands, "cmd_look"):
            ocean.command_board(self.session, [ocean._name(self.player.name, ocean.state(self.player))])
        commands.COMMANDS["stat"](self.session, [])
        self.assertIn("Speed 0 units/sec", self.session.send.call_args.args[0])
        ocean.command_launch(self.session, [])
        ocean.command_course(self.session, ["1300", "1000"])
        commands.COMMANDS["stat"](self.session, ["boat"])
        status = self.session.send.call_args.args[0]
        self.assertIn("Speed 25 units/sec", status)
        self.assertIn("Course: X 1300.0, Z 1000.0", status)
        self.assertIn("ETA 0m 12s", status)
        self.session.send.reset_mock()
        for _ in range(12):
            ocean.tick_boats([self.session], 1)
        lines = [c.args[0] for c in self.session.send.call_args_list]
        reports = [line for line in lines if "[Sailing]" in line]
        alerts = [line for line in lines if "[Port proximity]" in line]
        self.assertEqual(len(reports), 2)
        self.assertTrue(all(line.endswith("\r\n") for line in reports))
        self.assertIn("X 1125.0", reports[0])
        self.assertIn("175.0 units remaining", reports[0])
        self.assertEqual(len(alerts), 2)
        self.assertIn("Destination detected 100.0", alerts[0])
        self.assertIn("In docking range!", alerts[1])
        self.assertFalse(any("Origin" in line for line in alerts))
        self.assertTrue(any("You arrive" in line for line in lines))
        self.assertIn("Destination", self.player.boat_state["discovered"])
        self.session.send.reset_mock()
        ocean.tick_boats([self.session], 5)
        self.session.send.assert_not_called()
        ocean.command_stat(self.session, [])
        self.assertIn("Speed 0 units/sec", self.session.send.call_args.args[0])
        self.assertIn("Course: none", self.session.send.call_args.args[0])

    def test_return_to_departure_port_and_reentry(self):
        ocean.command_setport(self.session, ["1000", "1000", "Origin"])
        ocean.buy_boat(self.session)
        with patch.object(commands, "cmd_look"):
            ocean.command_board(self.session, [ocean._name(self.player.name, ocean.state(self.player))])
        ocean.command_launch(self.session, [])
        for _ in range(3):
            ocean.tick_boats([self.session], 1)
        self.session.send.reset_mock()
        ocean.command_course(self.session, ["1000", "1000"])
        for _ in range(3):
            ocean.tick_boats([self.session], 1)
        lines = [c.args[0] for c in self.session.send.call_args_list]
        self.assertTrue(any("[Port proximity] Origin" in line and "In docking range" in line for line in lines))
        self.assertEqual(sum("[Port proximity]" in line for line in lines), 1)

    def test_port_registration_is_immortal_only(self):
        self.session.account.staff_level = "player"
        ocean.command_setport(self.session, ["10", "10", "Not", "Allowed"])
        self.assertFalse(ocean.ports())


if __name__ == "__main__":
    unittest.main()
