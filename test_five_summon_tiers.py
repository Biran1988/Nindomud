import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import data_summons as d
import sage_mode
import pve_balance

class SummonTierTests(unittest.TestCase):
    def test_all_six_families_have_five_level_gated_tiers(self):
        self.assertEqual(len(d.CONTRACTS),6)
        for family,tiers in d.CONTRACT_TIERS.items():
            self.assertEqual(len(tiers),5)
            self.assertEqual([t["unlock_level"] for t in tiers],[20,65,125,185,250])
            self.assertEqual(tiers[0]["unlock_level"],d.CONTRACTS[family]["unlock_level"])
            self.assertIsNone(d.best_available_tier(family,19))
            self.assertEqual(len({t["key"] for t in tiers}),5)
            self.assertEqual(sorted(t["base_modifier"] for t in tiers),[t["base_modifier"] for t in tiers])
            for index,t in enumerate(tiers,1):
                self.assertIs(d.best_available_tier(family,t["unlock_level"]),t)
                self.assertIs(d.tier_for_number(family,index),t)
                self.assertIs(d.tier_by_key(t["key"]),t)
            self.assertIsNone(d.tier_for_number(family,6))

    def test_revised_names_and_separate_stomach(self):
        names = {
            "toad": ["Gamatatsu","Gamakichi","Gamahiro","Gamaken","Gamabunta"],
            "snake": ["a Small Snake","a Giant Snake","Aoda","Manda","Manda II"],
            "slug": ["a Katsuyu Fragment","Small Katsuyu","a Lesser Katsuyu Division","a Greater Katsuyu Division","Giant Katsuyu"],
            "ninken": ["Pakkun","Shiba","Urushi","Bull","the Eight Ninja Hounds"],
            "monkey": ["a Young Monkey","a Battle Monkey","Enra","an Adamantine Monkey Guardian","Monkey King Enma"],
            "salamander": ["a Young Salamander","a Venomous Salamander","a Black Salamander","a Giant Salamander","Ibuse"],
        }
        for family, expected in names.items():
            self.assertEqual([tier["display_name"] for tier in d.CONTRACT_TIERS[family]],expected)
        self.assertEqual(d.best_available_tier("toad",250)["mechanic"],"fighter")
        self.assertEqual(d.TOAD_STOMACH["mechanic"],"trap")
        self.assertEqual(d.TOAD_STOMACH["unlock_level"],250)
        self.assertNotIn(d.TOAD_STOMACH,d.CONTRACT_TIERS["toad"])
        self.assertIs(d.tier_by_key(d.TOAD_STOMACH["key"]),d.TOAD_STOMACH)

    def test_legendary_signature_cooldown(self):
        import combat
        summon=NS(name="Ibuse")
        mob=NS(active_status_effects={})
        session=NS(send=Mock())
        with patch("combat.time.time",return_value=100),patch("combat.random.randint",return_value=1):
            self.assertTrue(combat._summon_signature(session,summon,mob,"stunned",3,"uses mist",25))
            self.assertEqual(mob.active_status_effects["stunned"]["duration"],3)
            mob.active_status_effects.clear()
            self.assertFalse(combat._summon_signature(session,summon,mob,"stunned",3,"uses mist",25))

    def test_tier_selection_cannot_bypass_level_or_contract(self):
        player=NS(level=65,chakra=100,health=100,active_status_effects={},signed_summoning_contracts=["toad"])
        session=NS(player=player,combat_target=None,pvp_target=None,send=Mock())
        with patch("whirlpool_fuinjutsu.blocks_summoning",return_value=False), patch("combat.dismiss_summon"), patch("combat.spawn_summon",return_value=NS(name="a small toad")) as spawn:
            sage_mode.summon_command(session,["toad","5"])
            sage_mode.summon_command(session,["toad","stomach"])
            sage_mode.summon_command(session,["snake","1"])
            spawn.assert_not_called()
            self.assertEqual(player.chakra,100)
            sage_mode.summon_command(session,["toad","1"])
            spawn.assert_called_once_with(player,d.tier_for_number("toad",1))
            self.assertEqual(player.chakra,100-sage_mode.SUMMON_COST)

    def test_tier_budgets_increase(self):
        actor=NS(level=250)
        mob=NS(balanced_defense_dexterity=50)
        budgets=[pve_balance.companion_damage(actor,mob,100000,tier_number=t) for t in range(1,6)]
        self.assertEqual(budgets,sorted(set(budgets)))

if __name__=="__main__":
    unittest.main()
