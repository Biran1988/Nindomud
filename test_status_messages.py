"""Regression coverage for victim and observer status-effect grammar."""
import unittest
from unittest.mock import patch
import status_effects
import combat
import data_jutsu
import mob_jutsu
import test_mob_jutsu
from models import Player
from types import SimpleNamespace as NS
from unittest.mock import Mock


class StatusMessageTests(unittest.TestCase):
    def test_all_visible_effects_have_recipient_messages(self):
        visible = {key for key, art in status_effects.EFFECT_DEFS.items() if art.get('message')}
        self.assertEqual(visible, set(status_effects.RECIPIENT_MESSAGES))
        for key in visible:
            with self.subTest(effect=key):
                self.assertEqual(status_effects.effect_message(key, 'Bandit'), status_effects.EFFECT_DEFS[key]['message'].format(target='Bandit'))
                self.assertNotRegex(status_effects.effect_message(key), r"\b[Yy]ou (is|looks|loses|feels|staggers|falls)\b|\b[Yy]ou's\b")
        self.assertIsNone(status_effects.effect_message('personal_sealed'))

    def test_exact_victim_messages(self):
        expected = {'paralyzed': "You are paralyzed and can't act!", 'genjutsu_locked': "You are trapped in a genjutsu and can't act!", 'confused': 'You look confused.', 'soundless': 'You lose focus in the impossible silence.', 'asleep': 'You fall asleep beneath illusory feathers.', 'drained': 'Your chakra is being drained away.', 'narakumi': "You are trapped in Narakumi's grip, your reflexes dulled."}
        for key, msg in expected.items():
            self.assertEqual(status_effects.effect_message(key), msg)

    def test_npc_kanashibari_sends_correct_victim_message(self):
        helper = test_mob_jutsu.MobJutsuTests()
        mob = helper.make_mob(50, 'genjutsu')
        session = helper.make_session()
        art = data_jutsu.JUTSU['kanashibari']
        with patch('mob_jutsu.available_jutsu', return_value=[('kanashibari', art)]), \
             patch('mob_jutsu.time.time', return_value=100.0), \
             patch('mob_jutsu.random.randint', side_effect=[1, 1, 100, 1]), \
             patch('mob_jutsu.random.choice', side_effect=lambda seq: seq[0]), \
             patch('combat.roll_jutsu_damage', return_value=(20, False)):
            self.assertTrue(mob_jutsu.try_cast(session, mob))
        self.assertIn('paralyzed', session.player.active_status_effects)
        self.assertIn("&RYou are paralyzed and can't act!&x", [c.args[0] for c in session.send.call_args_list])

    def test_pvp_kanashibari_uses_both_perspectives(self):
        caster = Player('Caster', 'Caster', primary_class='genjutsu', level=75)
        victim = Player('Victim', 'Victim', level=50, health=500, maximum_health=500)
        caster.room_vnum = victim.room_vnum = 1
        caster.chakra = caster.maximum_chakra = 9999
        attacker = NS(player=caster, send=Mock(), pending_cast=None)
        defender = NS(player=victim, send=Mock(), pending_cast=None)
        with patch.object(combat.pvp_organizations, 'check', return_value=True), \
             patch.object(combat.world.WORLD, 'get', return_value=combat.world.Room(1, 'Arena', 'Test.', safe=False)), \
             patch.object(combat, '_can_use_jutsu', return_value=True), \
             patch.object(combat.random, 'randint', side_effect=[1, 100, 1]), \
             patch.object(combat, 'roll_jutsu_damage', return_value=(20, False)), \
             patch.object(combat, '_jutsu_damage_bonus', return_value=0), \
             patch.object(combat, 'grow_skill_from_usage'):
            combat.use_jutsu_on_player(attacker, 'kanashibari', defender)
        self.assertIn('paralyzed', victim.active_status_effects)
        self.assertIn("You are paralyzed and can't act!", [c.args[0] for c in defender.send.call_args_list])
        self.assertIn("Victim is paralyzed and can't act!", [c.args[0] for c in attacker.send.call_args_list])
