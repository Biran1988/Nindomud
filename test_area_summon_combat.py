import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock,patch
import combat
import data_jutsu
import jutsu_shortcuts
import sage_mode
import summon_combat
from models import Player

class AreaAndSummonTests(unittest.TestCase):
    def test_non_elemental_area_arts(self):
        for school in ("ninjutsu","taijutsu","genjutsu","bukijutsu"):
            arts=[(key,art) for key,art in data_jutsu.JUTSU.items()
                  if art.get("area_splash_percent")==65 and art["class_requirement"]==school]
            self.assertEqual(sorted(a["level_requirement"] for _,a in arts),[35,125])
            for key,art in arts:
                self.assertEqual(art["element"],"none")
                self.assertEqual(art["jutsu_type"],"area")
                self.assertIn(key,jutsu_shortcuts.JUTSU_SHORTCUTS)

    def test_in_combat_summoning_and_shared_cooldown(self):
        p=Player("Caller","Caller",level=125,health=500,chakra=500)
        p.signed_summoning_contracts=["toad"]
        s=NS(player=p,combat_target=object(),pvp_target=None,send=Mock())
        with patch("summon_combat.time.time",return_value=100),patch("whirlpool_fuinjutsu.blocks_summoning",return_value=False),patch("combat.dismiss_summon"),patch("combat.spawn_summon",return_value=NS(name="Gamahiro")) as spawn:
            sage_mode.summon_command(s,["toad","3"])
            spawn.assert_called_once()
            self.assertEqual(p.summon_ready_at,160)
            self.assertEqual(p.chakra,500-sage_mode.SUMMON_COST)
            sage_mode.summon_command(s,["toad","1"])
            spawn.assert_called_once()
        summon_combat.delay_replacement(p,now=200)
        self.assertEqual(summon_combat.remaining(p,now=201),59)
        self.assertEqual(Player.from_dict(p.to_dict()).summon_ready_at,260)

    def test_protected_and_hostile_summons(self):
        a=NS(player=NS(name="Attacker",pvp_organization="anbu"),group=None)
        b=NS(player=NS(name="Owner",health=100,pvp_organization="root"),state=NS(name="PLAYING"))
        mob=NS(summon_owner="Owner",room_vnum=9001)
        with patch("summon_combat.owner_session",return_value=b),patch("world.WORLD.get",return_value=NS(safe=False)):
            self.assertTrue(summon_combat.can_attack(a,mob))
            self.assertFalse(summon_combat.can_attack(b,mob))
            b.player.pvp_organization=""
            self.assertFalse(summon_combat.can_attack(a,mob))
        b.player.pvp_organization="root"
        with patch("summon_combat.owner_session",return_value=b),patch("world.WORLD.get",return_value=NS(safe=True)):
            self.assertFalse(summon_combat.can_attack(a,mob))

    def test_defeat_no_normal_rewards(self):
        mob=NS(summon_owner="Owner",summon_tier_key="toad_2",name="Gamakichi",room_vnum=9001,health=0,respawns=False)
        owner=NS(player=NS(name="Owner"),send=Mock(),combat_target=None,pvp_target=None)
        attacker=NS(player=NS(npc_kills=0,ryo=0,experience=0),send=Mock(),combat_target=mob)
        with patch("summon_combat.owner_session",return_value=owner),patch("combat.mobs_in_room",return_value=[mob]),patch("combat.remove_mob") as remove,patch("combat.reset_summon_round_state"),patch("summon_combat.time.time",return_value=100),patch("session.ACTIVE_SESSIONS",[owner,attacker]):
            combat.handle_mob_defeat(attacker,mob)
            remove.assert_called_once_with(mob)
            self.assertEqual(owner.player.summon_ready_at,160)
            self.assertIsNone(attacker.combat_target)
            self.assertEqual((attacker.player.npc_kills,attacker.player.ryo,attacker.player.experience),(0,0,0))
