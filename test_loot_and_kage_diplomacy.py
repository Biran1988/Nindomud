import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import loot_bonuses as loot
import village_diplomacy as dip
import crafted_identity

class LootAndDiplomacyTests(unittest.TestCase):
    def test_roll_is_individual_and_eligible(self):
        proto={"item_type":"weapon","level":90}
        rng=Mock()
        rng.randint.side_effect=[1,4]
        rng.choice.return_value="keen"
        with patch.object(loot,"_prototype",return_value=proto):
            item=loot.roll("A Test Sword",rng)
            self.assertEqual(loot.stat(item,"hitroll"),4)
            self.assertEqual(loot.stat(item,"damroll"),0)
            self.assertEqual(loot.stat("A Test Sword","hitroll"),0)
            self.assertEqual(loot.roll(item,rng),item)
            self.assertEqual(crafted_identity.display(item),"A Test Sword")
        with patch.object(loot,"_prototype",return_value={"item_type":"food"}):
            self.assertEqual(loot.roll("Rice",rng),"Rice")
    def test_kage_proposal_requires_other_kage(self):
        a=NS(player=NS(village="leaf",is_kage=True),send=Mock())
        b=NS(player=NS(village="sand",is_kage=True),send=Mock())
        outsider=NS(player=NS(village="sand",is_kage=False),send=Mock())
        state={}
        with patch.object(dip,"_load",return_value=state),patch.object(dip,"_save_proposals"),patch.object(dip,"set_relation") as change:
            dip.command(a,["propose","sand"])
            self.assertEqual(state["_proposals"]["leaf|sand"],"leaf")
            dip.command(a,["accept","sand"])
            dip.command(outsider,["accept","leaf"])
            change.assert_not_called()
            dip.command(b,["accept","leaf"])
            change.assert_called_once_with("sand","leaf","allied")
