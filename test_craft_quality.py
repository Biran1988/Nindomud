"""Workmanship, actual crafting and legacy compatibility."""
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace as NS

import commands
import craft_quality as q
import crafted_identity
import equipment_durability
import olc
import world_persistence
from models import Player


class CraftQualityTests(unittest.TestCase):
    def test_quality_boundaries(self):
        self.assertEqual(q.roll_quality(24), "ordinary")
        for percent in (0,25,50,75,100,150):
            self.assertEqual(sum(q.odds(percent)), 100)
        for roll, expected in ((25,"ordinary"),(26,"superior"),(65,"superior"),
                               (66,"exceptional"),(90,"exceptional"),(91,"masterwork")):
            self.assertEqual(q.roll_quality(100, lambda a,b: roll), expected)
        self.assertEqual(q.roll_quality(75, lambda a,b: 99), "masterwork")

    def test_removed_pattern_save_field_is_ignored(self):
        p = Player.from_dict({"name":"Old","account_name":"Old",
                              "forge_recipes":{"Make Sword":["tempered"]}})
        self.assertNotIn("forge_recipes", p.to_dict())
        p.learned_skills = ["Make Sword"]
        self.assertNotIn("pattern", "\n".join(q.recipe_lines(p)).lower())

    def test_real_forge_quality_and_exact_vnum(self):
        p = Player("Maker","Maker",primary_class="bukijutsu",level=100,stamina=500)
        p.learned_skills = ["Make Sword"]
        p.practiced_skills = ["Make Sword"]
        p.skill_proficiencies["Make Sword"] = 100
        p.inventory = ["An Iron Ingot"]*4
        s = NS(player=p,send=Mock(),is_busy=lambda:False,account=NS(staff_level="player"),
               start_timed_action=lambda a,b,cb: cb(), connection_ip="",
               enter_single_line=lambda a,cb: cb("iron pattern tempered"))
        before = set(olc.OBJECT_TEMPLATES)
        try:
            with patch("craft_quality.roll_quality",return_value="masterwork"), \
                 patch("world_autosave.mark_dirty"), patch("combat.grow_skill_from_usage"), \
                 patch("jobs.try_deduct_action_stamina",return_value=True):
                commands.cmd_craft(s, ["weapon","sword","One","Blade"])
                commands.cmd_craft(s, ["weapon","sword","One","Blade"])
            gear = [x for x in p.inventory if crafted_identity.marked(x)]
            self.assertEqual(len(gear),2)
            a,b = [crafted_identity.resolve(x)[1] for x in gear]
            self.assertEqual(a["craft_quality"],"masterwork")
            self.assertNotIn("craft_pattern",a)
            self.assertNotIn("craft_pattern",b)
            self.assertEqual(a["stat_bonuses"],{"hitroll":12,"damroll":12})
            self.assertEqual(b["stat_bonuses"],{"hitroll":12,"damroll":12})
            self.assertEqual(equipment_durability.state(a),(3375,3375))
            self.assertEqual(equipment_durability.state(b),(3375,3375))
            snapshot=world_persistence.snapshot_world()
            self.assertNotIn("craft_pattern",snapshot["items"][str(crafted_identity.vnum(gear[0]))])
            p.learned_skills.append("Examine")
            p.practiced_skills.append("Examine")
            p.skill_proficiencies["Examine"]=100
            with patch("combat.grow_skill_from_usage"):
                commands.cmd_examine(s,["1.one","blade"])
            self.assertIn("Workmanship",s.send.call_args.args[0])
            self.assertIn("Masterwork",s.send.call_args.args[0])
        finally:
            for v in set(olc.OBJECT_TEMPLATES)-before:
                olc.OBJECT_TEMPLATES.pop(v,None)

    def test_legacy_gear_and_unknown_pattern(self):
        legacy={"item_type":"weapon","craft_materials":["steel ingot"]*2,
                "stat_bonuses":{"hitroll":24,"damroll":24},"durability":1200}
        self.assertEqual(equipment_durability.state(legacy),(1200,5000))
        self.assertEqual(q.description(legacy),"Ordinary")
        p=Player("Maker","Maker",primary_class="bukijutsu",level=100,stamina=500)
        p.learned_skills=p.practiced_skills=["Make Armor"]
        p.skill_proficiencies["Make Armor"]=100
        p.inventory=["An Iron Ingot"]*2
        s=NS(player=p,send=Mock(),is_busy=lambda:False,start_timed_action=Mock(),
             enter_single_line=lambda a,cb: cb("iron pattern refined"))
        commands.cmd_craft(s,["armor","body","Test","pattern","refined"])
        s.start_timed_action.assert_not_called()
        self.assertEqual(len(p.inventory),2)
        self.assertIn("removed",s.send.call_args.args[0])
        old = {"item_type":"weapon", "craft_materials":["iron ingot"]*2,
               "craft_quality":"masterwork", "craft_pattern":"tempered"}
        self.assertEqual(equipment_durability.state(old),(5063,5063))
        self.assertEqual(q.description(old),"Masterwork")
