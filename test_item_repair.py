import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import commands, item_repair, olc, equipment_durability, tool_durability
from models import Player

class RepairTests(unittest.TestCase):
    def test_worn_item_survives_full_inventory_and_repair(self):
        p=Player("Tester","Tester",stamina=100)
        item="Blade [forged-vnum:845001]"
        proto=olc.default_object(845001,"Blade")
        proto.update(item_type="weapon",wear_loc="wielded",craft_materials=["iron ingot"]*2,
                     crafted_vnum_identity=True, durability=1,max_durability=2500,
                     stat_bonuses={"damroll":10})
        p.equipment={"wielded":item}
        p.inventory=["An Iron Ingot"]+["Junk "+str(i) for i in range(19)]
        s=NS(player=p,send=Mock(),is_busy=lambda:False,start_timed_action=lambda a,b,c:c())
        with patch.dict(olc.OBJECT_TEMPLATES,{845001:proto},clear=True), \
             patch("storage.save_player"),patch("world_autosave.mark_dirty"), \
             patch("jobs.try_deduct_action_stamina",return_value=True):
            self.assertTrue(equipment_durability.wear_weapon(s))
            self.assertEqual(proto["durability"],0)
            self.assertIn(item,p.inventory)
            self.assertNotIn("wielded",p.equipment)
            commands.cmd_wield(s,["blade"])
            self.assertNotIn("wielded",p.equipment)
            item_repair.command(s,["blade"])
            self.assertEqual(proto["durability"],2500)
            self.assertNotIn("An Iron Ingot",p.inventory)
            self.assertIn(item,p.inventory)
    def test_tool_repair_preserves_diamond_and_zero(self):
        p=Player("Tester","Tester",stamina=100)
        p.inventory=["A Copper Hoe [diamond] [0/500 uses]","A Copper Ingot"]
        proto=olc.default_object(20802,"A Copper Hoe")
        proto.update(item_type="tool",wear_loc="tool")
        s=NS(player=p,send=Mock(),is_busy=lambda:False,start_timed_action=lambda a,b,c:c())
        with patch.dict(olc.OBJECT_TEMPLATES,{20802:proto},clear=True), \
             patch("storage.save_player"),patch("jobs.try_deduct_action_stamina",return_value=True):
            commands.cmd_hold(s,["hoe"])
            self.assertNotIn("tool",p.equipment)
            item_repair.command(s,["hoe"])
            self.assertEqual(p.inventory,["A Copper Hoe [diamond] [500/500 uses]"])
        self.assertEqual(tool_durability.spend_use("A Copper Hoe [1/250 uses]"),"A Copper Hoe [0/250 uses]")

    def test_final_tool_use_destroys_only_held_instance(self):
        p=Player("Tester","Tester",stamina=100)
        tool="A Copper Hoe [diamond] [1/500 uses]"
        p.equipment={"tool":tool}
        p.inventory=[tool,"A Copper Ingot"]
        s=NS(player=p,send=Mock())
        with patch("commands._apply_equipment_stat_bonuses") as bonuses, \
             patch("storage.save_player") as save:
            self.assertTrue(commands._use_held_job_tool(s,tool))
            self.assertNotIn("tool",p.equipment)
            self.assertEqual(p.inventory,[tool,"A Copper Ingot"])
            bonuses.assert_called_once_with(p,tool,sign=-1)
            save.assert_called_once_with(p)
            self.assertIn("destroyed",s.send.call_args.args[0])

    def test_penultimate_tool_use_keeps_tool(self):
        p=Player("Tester","Tester",stamina=100)
        tool="A Copper Hoe [2/250 uses]"
        p.equipment={"tool":tool}
        s=NS(player=p,send=Mock())
        self.assertTrue(commands._use_held_job_tool(s,tool))
        self.assertEqual(p.equipment["tool"],"A Copper Hoe [1/250 uses]")
