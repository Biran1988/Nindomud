import unittest
import commands
import help_system


class ExamHelpTests(unittest.TestCase):
    def test_exam_guides(self):
        pages = {p['primary_keyword']: p for p in help_system.DEFAULT_HELP_ENTRIES}
        for key in ('level', 'promotion', 'exam'):
            for count in ('75', '750'):
                self.assertIn(count + ' completed missions' if key != 'exam' else count + ' missions', pages[key]['body'])
        self.assertIn('special jonin exam', pages['special jounin exam']['keywords'])
        self.assertIn('ATTACK EXAMINER', pages['special jounin exam']['body'])
        self.assertIn('grand jounin exam', pages['jounin exam']['keywords'])
        for text in ('EXAM STATUS', 'RECOVER INTEL', '24 hours', 'SOLVE', '150%'):
            self.assertIn(text, pages['jounin exam']['body'])
