import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace as NS
import commands, farming, olc
from models import Player

class SeedFarmingTests(unittest.TestCase):
    def setUp(self):
        self.p=Player("Farmer","Farmer",stamina=100)
        self.p.room_vnum=42
        self.p.equipment={"tool":"A Copper Hoe"}
        self.p.job_levels["farming"]=20
        self.p.inventory=["Medicinal Herb Seeds","Carrot Seeds"]
        self.s=NS(player=self.p,send=Mock(),is_busy=lambda:False,start_timed_action=lambda a,b,c:c())
    def test_seed_consumed_and_offline_maturity(self):
        with patch.object(commands.world.WORLD,"get",return_value=NS(biome="plains")), \
             patch("storage.save_player"),patch("commands._award_job_action_xp") as award, \
             patch("time.time",return_value=1000) as clock:
            commands.cmd_plant(self.s,["medicinal","herbs"])
            self.assertNotIn("Medicinal Herb Seeds",self.p.inventory)
            self.assertEqual(self.p.farm_plots,[{"crop":"medicinal herbs","room":42,"ready_at":1240}])
            self.assertEqual(self.p.equipment["tool"],"A Copper Hoe [249/250 uses]")
            commands.cmd_harvest(self.s,["all"])
            self.assertEqual(len(self.p.farm_plots),1)
            award.assert_not_called()
            self.s.player=Player.from_dict(self.p.to_dict())
            clock.return_value=1240
            self.s.player.room_vnum=43
            commands.cmd_harvest(self.s,["all"])
            self.assertEqual(len(self.s.player.farm_plots),1)
            self.s.player.room_vnum=42
            commands.cmd_harvest(self.s,["all"])
            self.assertEqual(self.s.player.farm_plots,[])
            self.assertIn("Medicinal Herbs",self.s.player.inventory)
            award.assert_called_once_with(self.s,"farming",35)
    def test_missing_seed_and_tier_gate(self):
        with patch.object(commands.world.WORLD,"get",return_value=NS(biome="plains")),patch("storage.save_player"):
            commands.cmd_plant(self.s,["potato"])
            self.assertEqual(self.p.farm_plots,[])
            self.p.inventory.append("Pepper Seeds")
            commands.cmd_plant(self.s,["pepper"])
            self.assertIn("Pepper Seeds",self.p.inventory)
            self.assertEqual(self.p.farm_plots,[])
    def test_catalog_progression(self):
        values=sorted(farming.CROPS.values(),key=lambda x:x[1])
        self.assertEqual([v[2] for v in values],sorted(v[2] for v in values))
        self.assertEqual(len(farming.SEED_VNUMS),len(farming.CROPS))

    def test_ready_notices_are_per_plot_global_and_persistent(self):
        self.p.farm_plots = [
            {"crop": "carrot", "room": 42, "ready_at": 1100},
            {"crop": "carrot", "room": 43, "ready_at": 1100},
            {"crop": "medicinal herbs", "room": 44, "ready_at": 1200},
        ]
        self.p.room_vnum = 9000
        self.s.send_prompt = Mock()
        with patch("storage.save_player") as save:
            farming.notify_ready_plots(self.s, now=1099)
            self.s.send.assert_not_called()
            save.assert_not_called()
            farming.notify_ready_plots(self.s, now=1100)
            self.assertEqual(self.s.send.call_count, 2)
            self.assertIn("Plot 1: Carrot", self.s.send.call_args_list[0].args[0])
            self.assertIn("Plot 2: Carrot", self.s.send.call_args_list[1].args[0])
            save.assert_called_once_with(self.p)
            self.s.send_prompt.assert_called_once()
            # Simulate reconnect/reboot with the persisted notification markers.
            self.s.player = Player.from_dict(self.p.to_dict())
            farming.notify_ready_plots(self.s, now=1199)
            self.assertEqual(self.s.send.call_count, 2)
            farming.notify_ready_plots(self.s, now=1200)
            self.assertEqual(self.s.send.call_count, 3)
            self.assertIn("Plot 3: Medicinal Herbs", self.s.send.call_args.args[0])
            farming.notify_ready_plots(self.s, now=1300)
            self.assertEqual(self.s.send.call_count, 3)
            self.assertEqual(save.call_count, 2)
