import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace as NS
import commands, data_crafting as dc, crafted_identity, equipment_durability, olc
from models import Player

class TailoringTests(unittest.TestCase):
    def test_first_eligible_fabric(self):
        p=Player("Tailor","Tailor",primary_class="bukijutsu",level=250)
        p.inventory=["A Piece of Kevlar","A Piece of Canvas","A Piece of Satin","A Piece of Canvas","A Piece of Satin"]
        self.assertEqual(dc.first_fabric(p),"canvas")
        p.primary_class="ninjutsu"
        self.assertEqual(dc.first_fabric(p),"satin")
        p.inventory=["An Iron Ingot"]*2
        self.assertIsNone(dc.first_fabric(p))

    def test_armor_stats_durability_and_material_consumption(self):
        p=Player("Tailor","Tailor",primary_class="bukijutsu",level=250,stamina=500)
        p.learned_skills=p.practiced_skills=["Make Armor"]
        p.inventory=["An Iron Ingot"]*2+["A Piece of Leather"]*2+["A Piece of Kevlar"]*2
        s=NS(player=p,send=Mock(),is_busy=lambda:False,account=NS(staff_level="player"),
             start_timed_action=lambda a,b,cb: cb(),connection_ip="")
        before=set(olc.OBJECT_TEMPLATES)
        try:
            with patch("jobs.try_deduct_action_stamina",return_value=True),patch("world_autosave.mark_dirty"):
                commands.cmd_craft(s,["armor","body","Travel","Coat"])
            item=next(i for i in p.inventory if crafted_identity.marked(i))
            proto=crafted_identity.resolve(item)[1]
            self.assertEqual(proto["craft_materials"],["leather"]*2)
            self.assertEqual(proto["stat_bonuses"],{"armor_class":-40})
            self.assertEqual(equipment_durability.state(proto),(5000,5000))
            self.assertEqual(p.inventory.count("An Iron Ingot"),2)
            self.assertEqual(p.inventory.count("A Piece of Kevlar"),2)
        finally:
            for v in set(olc.OBJECT_TEMPLATES)-before:
                olc.OBJECT_TEMPLATES.pop(v,None)

    def test_legacy_armor_and_registration(self):
        proto={"item_type":"armor","craft_materials":["iron ingot"]*2,"durability":500}
        self.assertEqual(equipment_durability.state(proto),(500,2500))
        before=set(olc.OBJECT_TEMPLATES)
        try:
            ids=dc.register_textiles()
            self.assertEqual(len(ids),4)
            for key, recipe in dc.BACKPACK_RECIPES.items():
                self.assertEqual(olc.OBJECT_TEMPLATES[recipe["vnum"]]["container_capacity"],recipe["capacity"])
        finally:
            for v in set(olc.OBJECT_TEMPLATES)-before:
                olc.OBJECT_TEMPLATES.pop(v,None)
