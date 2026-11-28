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
