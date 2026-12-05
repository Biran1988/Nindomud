"""Focused regression coverage for the dependent ordinary-PvE budgets."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import pve_balance as balance
import mob_balance

class PvEBudgetTests(unittest.TestCase):
    def setUp(self):
        self.actor=NS(level=250,maximum_health=5000,health=4000,chakra=500)
        self.mob=NS(level=250,max_health=mob_balance.base_hp(250),balanced_defense_dexterity=50,
                    damage_dice="1d4+3",strength=15)
        self.boss=NS(level=250,max_health=100000,balanced_defense_dexterity=None,
                     damage_dice="1d4+3",strength=15)
        self.art={"level_requirement":250,"tier":5}

    def test_player_jutsu_have_no_damage_ceiling(self):
        for level in (1, 20, 250):
            self.actor.level = level
            for klass in ('ninjutsu', 'taijutsu', 'genjutsu', 'bukijutsu'):
                for tier in range(1, 6):
                    art = {'class_requirement': klass, 'tier': tier, 'level_requirement': 1}
                    for target in (self.mob, self.boss):
                        for damage in (0, 50, 100000, 10000000):
                            self.assertEqual(balance.player_jutsu_damage(self.actor, art, target, damage), damage)
        self.mob.max_health *= 4
        self.assertEqual(balance.player_jutsu_damage(self.actor,self.art,self.mob,100000),100000)

    def test_companions_and_stomach(self):
        self.assertEqual(balance.companion_damage(self.actor,self.mob,100000,clone=True),
                         mob_balance.base_hp(250)*2//100)
        self.assertEqual(balance.companion_damage(self.actor,self.mob,100000),
                         mob_balance.base_hp(250)*4//100)
        self.assertEqual(balance.companion_damage(self.actor,self.boss,100000),100000)
        self.assertEqual(balance.stomach_damage(self.actor,self.mob,100000),100000)

    def test_slug_healing_is_bounded_and_charged_only_for_actual_healing(self):
        self.assertEqual(balance.slug_healing(self.actor,32),(300,150))
        self.actor.chakra=10
        self.assertEqual(balance.slug_healing(self.actor,32),(20,10))
        self.actor.health=4997
        self.assertEqual(balance.slug_healing(self.actor,32),(3,2))
        self.actor.chakra=0
        self.assertEqual(balance.slug_healing(self.actor,32),(0,0))

    def test_spawned_npc_damage_and_control(self):
        self.assertEqual(balance.npc_jutsu_cap(self.mob),20)
        with patch("mob_balance.target_damage_for_level",return_value=99999):
            self.assertEqual(balance.npc_jutsu_cap(self.mob),20)
        self.assertEqual(balance.npc_effect_duration(self.mob,"stunned",12),3)
        self.assertEqual(balance.npc_effect_duration(self.boss,"stunned",12),12)

    def test_traps_and_lingering_damage_keep_custom_encounters(self):
        self.assertGreater(balance.delayed_trap_damage(self.mob,250,45),45)
        self.assertEqual(balance.delayed_trap_damage(self.mob,250,200),mob_balance.base_hp(250)*200//1000)
        self.assertEqual(balance.delayed_trap_damage(self.boss,250,45),45)
        self.assertEqual(balance.delayed_trap_damage(self.mob,None,45),45)
        self.assertEqual(balance.lingering_damage(self.mob,4),13)
        self.assertEqual(balance.lingering_damage(self.boss,4),4)

if __name__=="__main__":
    unittest.main()
