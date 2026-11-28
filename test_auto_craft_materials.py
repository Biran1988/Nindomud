import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace as NS
import commands, data_crafting as dc, crafted_identity, olc
from models import Player

class AutoMaterialsTests(unittest.TestCase):
    def test_first_complete_stack_not_highest_tier_or_second_ingot(self):
        p = Player("Maker","Maker",primary_class="bukijutsu",level=250)
        p.inventory = ["A Steel Ingot","An Iron Ingot","An Iron Ingot","A Steel Ingot","A Chakra Steel Ingot","A Chakra Steel Ingot"]
        self.assertEqual(dc.first_equipment_metal(p),"steel ingot")
        p.inventory.remove("A Steel Ingot")
        self.assertEqual(dc.first_equipment_metal(p),"iron ingot")
        p.primary_class = "ninjutsu"
        p.inventory = ["A Chakra Steel Ingot"]*2+["An Iron Ingot"]*2
        self.assertEqual(dc.first_equipment_metal(p),"iron ingot")
        p.inventory = ["A Chakra Steel Ingot"]*2+["An Iron Ingot [forged-vnum:1]"]*2
        self.assertIsNone(dc.first_equipment_metal(p))

    def test_recipe_selection(self):
        p=Player("Maker","Maker",primary_class="bukijutsu",level=250)
        p.inventory=["An Ironwood Log","An Iron Ingot","A Sturdy Oak Log","A Steel Ingot"]
        self.assertEqual(dc.first_recipe_tier(p,dc.TOOL_RECIPES),"steel")
        self.assertEqual(dc.first_recipe_tier(p,dc.BACKPACK_RECIPES,{"iron"}),"iron")
        p.inventory.remove("A Steel Ingot")
        self.assertEqual(dc.first_recipe_tier(p,dc.TOOL_RECIPES),"iron")

    def test_command_no_prompt_and_materials_locked(self):
        p=Player("Maker","Maker",primary_class="bukijutsu",level=250,stamina=500)
        p.learned_skills=p.practiced_skills=["Make Sword"]
        p.inventory=["A Steel Ingot","An Iron Ingot","An Iron Ingot","A Steel Ingot"]
        callbacks=[]
        s=NS(player=p,send=Mock(),is_busy=lambda:False,account=NS(staff_level="player"),
             start_timed_action=lambda a,b,cb: callbacks.append(cb), connection_ip="",
             enter_single_line=Mock())
        before=set(olc.OBJECT_TEMPLATES)
        try:
            with patch("jobs.try_deduct_action_stamina",return_value=True),patch("world_autosave.mark_dirty"):
                commands.cmd_craft(s,["weapon","sword","Blade"])
                s.enter_single_line.assert_not_called()
                p.inventory.remove("A Steel Ingot")
                callbacks.pop()()
                self.assertEqual(p.inventory.count("An Iron Ingot"),2)
                self.assertFalse(any(crafted_identity.marked(i) for i in p.inventory))
                commands.cmd_craft(s,["weapon","sword","Blade"])
                callbacks.pop()()
                gear=next(i for i in p.inventory if crafted_identity.marked(i))
                self.assertEqual(crafted_identity.resolve(gear)[1]["craft_materials"],["iron ingot"]*2)
                self.assertEqual(p.inventory.count("A Steel Ingot"),1)
        finally:
            for v in set(olc.OBJECT_TEMPLATES)-before:
                olc.OBJECT_TEMPLATES.pop(v,None)
