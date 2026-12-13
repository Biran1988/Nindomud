import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import data_crafting as crafting
import gems
import mining

class CraftingSkillTests(unittest.TestCase):
    def test_unlocks_five_levels_apart(self):
        player=NS(primary_class="bukijutsu",level=35,learned_skills=[],skill_proficiencies={})
        self.assertEqual(crafting.sync_forge_skills(player),["Make Armor","Make Sword","Make Kunai","Make Backpack","Make Pill","Make Antidote"])
        self.assertEqual(crafting.sync_forge_skills(player),[])
        self.assertFalse(crafting.forge_allowed(player,"shuriken"))
        player.primary_class="ninjutsu"
        self.assertFalse(crafting.forge_allowed(player,"armor"))
        player.level=105
        self.assertTrue(crafting.forge_allowed(player,"sword"))
        self.assertFalse(crafting.forge_allowed(player,"kunai"))
    def test_direct_commands_preserve_custom_names(self):
        session=NS(send=Mock())
        with patch("commands.cmd_craft") as forge:
            crafting.command(session,"sword",["A","Crimson","Blade"])
            forge.assert_called_with(session,["weapon","sword","A","Crimson","Blade"])
            crafting.command(session,"armor",["A","Travel","Coat"])
            forge.assert_called_with(session,["armor","body","A","Travel","Coat"])
            crafting.command(session,"armor",["head","A","War","Mask"])
            forge.assert_called_with(session,["armor","head","A","War","Mask"])
    def test_gems_disabled_at_all_pickaxe_tiers(self):
        self.assertTrue(all(value==0 for value in mining.GEM_CHANCE_BY_TIER.values()))
        self.assertIsNone(gems.roll_bonus_gem(100))

    def test_spaced_make_dispatch_and_legacy_mastery(self):
        session=NS(send=Mock())
        with patch("commands.cmd_craft") as craft:
            crafting.make_command(session,["backpack","canvas"])
            craft.assert_called_with(session,["backpack","canvas"])
            crafting.make_command(session,["blunt","My","Hammer"])
            craft.assert_called_with(session,["weapon","blunt","My","Hammer"])
            crafting.make_command(session,["pill","25"])
            craft.assert_called_with(session,["pill","medicine","25"])
        player=NS(primary_class="bukijutsu",level=55,
                  learned_skills=["Make Blunt Weapon","Make Exotic Weapon"],
                  practiced_skills=["Make Blunt Weapon"],practice_exempt_skills=["Make Exotic Weapon"],
                  skill_proficiencies={"Make Blunt Weapon":150,"Make Exotic Weapon":87,"Make Blunt":20},
                  signature_move="Make Blunt Weapon")
        self.assertTrue(crafting.migrate_make_skills(player))
        self.assertEqual(player.skill_proficiencies,{"Make Blunt":150,"Make Exotic":87})
        self.assertEqual(player.practiced_skills,["Make Blunt"])
        self.assertEqual(player.practice_exempt_skills,["Make Exotic"])
        self.assertEqual(player.signature_move,"Make Blunt")
        self.assertFalse(crafting.migrate_make_skills(player))
