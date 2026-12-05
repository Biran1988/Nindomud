"""Multi-enemy encounters retain one player attack turn and all NPC turns."""
import unittest
from unittest.mock import Mock, patch
import combat
import commands
import help_system
from models import Player
from session import Session, State


class MultiMobTests(unittest.TestCase):
    def setUp(self):
        self.session = Session(Mock(), Mock())
        self.session.state = State.PLAYING
        self.session.player = Player('MultiTester', 'MultiTester', level=35,
                                     room_vnum=91991, health=500, chakra=500, stamina=500,
                                     primary_class='taijutsu')
        self.session.send = Mock()
        self.mobs = [combat.Mob(i, 91992+i, 'foe '+str(i), 30, 5000, 5000, 91991, 0, 0)
                     for i in range(1,4)]
        self.stack = patch.dict(combat.MOBS_BY_ROOM, {91991:self.mobs.copy()})
        self.stack.start()
        self.addCleanup(self.stack.stop)
        self.addCleanup(patch.stopall)

    def test_area_hits_engage_all_and_each_retaliates_once(self):
        p = self.session.player
        art = 'sweeping roundhouse'
        p.learned_skills.append('Sweeping Roundhouse')
        p.skill_proficiencies['Sweeping Roundhouse'] = 100
        p.practiced_skills = ['Sweeping Roundhouse']
        with patch('combat._can_use_jutsu',return_value=True), patch('combat.random.randint',return_value=1):
            combat.use_jutsu(self.session, art, self.mobs[0])
        self.assertTrue(all(m.health < 5000 for m in self.mobs), self.session.send.call_args_list)
        self.assertEqual(combat.engaged_mobs(self.session), self.mobs)
        with patch('combat._resolve_primary_pulse') as melee, patch('combat._retaliate_mob') as reply:
            combat.resolve_pulse(self.session)
        melee.assert_called_once_with(self.session, retaliate=False)
        self.assertEqual([c.args[1] for c in reply.call_args_list],self.mobs)

    def test_uncapped_area_damage_respects_each_targets_barrier(self):
        import status_effects
        p = self.session.player
        p.level = 250
        p.chakra = p.maximum_chakra = 100000
        p.stamina = p.maximum_stamina = 100000
        art = 'sweeping roundhouse'
        p.learned_skills.append('Sweeping Roundhouse')
        p.skill_proficiencies['Sweeping Roundhouse'] = 100
        p.practiced_skills = ['Sweeping Roundhouse']
        for mob in self.mobs:
            mob.health = mob.max_health = 10000000
            mob.balanced_defense_dexterity = 50
        status_effects.apply_effect(self.mobs[0].active_status_effects, 'barrier')
        status_effects.apply_effect(self.mobs[2].active_status_effects, 'barrier')
        with patch('combat._can_use_jutsu',return_value=True), patch('combat.random.randint',return_value=1), patch('combat._mastery_damage',return_value=1000000):
            combat.use_jutsu(self.session, art, self.mobs[0])
        self.assertEqual(self.mobs[0].health, 9250000)
        import data_jutsu
        splash = 1000000 * data_jutsu.JUTSU[art].get('area_splash_percent',100)//100
        self.assertEqual(self.mobs[1].health, 10000000-splash)
        self.assertEqual(self.mobs[2].health, 10000000-splash*75//100)

    def test_explicit_focus_keeps_other_enemies(self):
        a,b,c=self.mobs
        combat.start_attack(self.session,a)
        self.assertTrue(combat.engage_damage_attack(self.session,b))
        combat.start_attack(self.session,c)
        self.assertIs(self.session.combat_target,c)
        self.assertEqual(combat.engaged_mobs(self.session),[a,b,c])
        combat.disengage_mob(self.session,b)
        self.assertIs(self.session.combat_target,c)
        combat.disengage_mob(self.session,c)
        self.assertIs(self.session.combat_target,a)
        self.session.combat_target=None
        self.assertEqual(combat.engaged_mobs(self.session),[])

    def test_primary_kill_preserves_survivors_and_no_double_player_turn(self):
        a,b,c=self.mobs
        for mob in self.mobs:
            combat.add_enemy(self.session,mob)
        def defeat(*args, **kwargs):
            a.health=0
            combat.disengage_mob(self.session,a)
        with patch('combat._resolve_primary_pulse',side_effect=defeat) as melee, patch('combat._retaliate_mob') as reply:
            combat.resolve_pulse(self.session)
        melee.assert_called_once()
        self.assertIs(self.session.combat_target,b)
        self.assertEqual([call.args[1] for call in reply.call_args_list],[b,c])

    def test_shared_mob_turn_only_once_and_movement_clears(self):
        a,b,c=self.mobs
        for mob in self.mobs:
            combat.add_enemy(self.session,mob)
        b.room_vnum+=1
        turns={id(a)}
        with patch('combat._resolve_primary_pulse'), patch('combat._retaliate_mob') as reply:
            combat.resolve_pulse(self.session,mob_turns_taken=turns)
        reply.assert_called_once_with(self.session,c)
        self.assertEqual(turns,{id(a),id(c)})
        self.session.player.room_vnum+=2
        combat.resolve_pulse(self.session)
        self.assertIsNone(self.session.combat_target)
        self.assertEqual(combat.engaged_mobs(self.session),[])

    def test_secondary_death_keeps_primary_and_other_foes(self):
        a,b,c=self.mobs
        for mob in self.mobs:
            combat.add_enemy(self.session,mob)
        b.health=0
        with patch('combat.remove_mob'),patch('combat._experience_reward',return_value=0),patch('storage.save_player'):
            combat.handle_mob_defeat(self.session,b)
        self.assertIs(self.session.combat_target,a)
        self.assertEqual(combat.engaged_mobs(self.session),[a,c])

    def test_actual_retaliation_damage_from_each_enemy(self):
        a,b,c=self.mobs
        for mob in self.mobs:
            combat.add_enemy(self.session,mob)
        p=self.session.player
        before=p.health
        # Suppress player strikes and make each NPC's single hit deterministic.
        # Alternate 1 (hit check) and 100 (dodge check).
        with patch('combat._resolve_primary_pulse'), patch('mob_jutsu.try_cast',return_value=False), patch('summon_combat.redirect_retaliation',return_value=False), patch('combat._mob_attack_damage',return_value=10), patch('combat.random.randint',side_effect=[1,100]*3):
            combat.resolve_pulse(self.session)
        self.assertEqual(p.health,before-30)
        for mob in self.mobs:
            self.assertTrue(any(mob.name+' strikes you' in str(call) for call in self.session.send.call_args_list))

    def test_queue_preserves_still_engaged_previous_focus(self):
        import jutsu_global_cooldown as queue
        a,b,c=self.mobs
        combat.add_enemy(self.session,a)
        p=self.session.player
        p.cooldowns[queue.COOLDOWN_KEY]=102
        callback=Mock()
        with patch('jutsu_global_cooldown.time.time',return_value=100):
            self.assertTrue(queue.queue_or_wait(self.session,'dynamic entry',[],callback))
        combat.add_enemy(self.session,b,focus=True)
        queue.process(self.session,now=103)
        callback.assert_called_once_with(self.session,'dynamic entry',['1.foe 1'])

    def test_exam_topics_available(self):
        pages={p['primary_keyword']:p for p in help_system.DEFAULT_HELP_ENTRIES}
        self.assertIn('exams',pages['exam']['keywords'])
        self.assertIn('100%',pages['genin exam']['body'])
        self.assertIn('chunin exam',pages['chuunin exam']['keywords'])
        self.assertIn('25 completed missions',pages['chuunin exam']['body'])
        self.assertIn('LEAVE CONFIRM',pages['chuunin exam']['body'])
