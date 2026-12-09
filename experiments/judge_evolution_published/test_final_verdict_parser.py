import unittest
from final_verdict_parser import parse_final_verdict as parse


class FinalVerdictTests(unittest.TestCase):
    def test_final_verdict_after_discussion_or_revision(self):
        for text,pred in [
            ('Possible labels are [[Correct]] and [[Incorrect]].\n\n[[Correct]]',1),
            ('Initial thought [[Correct]]. Rechecking reveals an error.\n[[Incorrect]]',0),
            ('[[Incorrect]]\nMore checking.\n[[Incorrect]]',0),
            ('Analysis\n**Final Verdict: [[Correct]]**',1),
            ('Analysis\n```\n[[Incorrect]]\n```',0),
        ]:
            with self.subTest(text=text):self.assertEqual(parse(text)['pred'],pred);self.assertTrue(parse(text)['valid'])
    def test_no_guessing_from_unfinished_or_ambiguous_output(self):
        for text in ['', 'Analysis only', '[[Correct]] then [[Incorrect]]\nWait, I should check if the',
                     '[[Correct]] or [[Incorrect]]','Earlier [[Incorrect]]\nFor example [[Correct]]','Correct',
                     '[[Incorrect]] then [[Correct]]\nBoth labels remain possible.']:
            with self.subTest(text=text):self.assertFalse(parse(text)['valid']);self.assertIsNone(parse(text)['pred'])
    def test_every_legacy_single_marker_decision_is_preserved(self):
        for text in ['[[Correct]]\nFurther explanation.','Analysis [[Incorrect]] anywhere.',
                     '**The final answer is [[Correct]]**']:
            self.assertTrue(parse(text)['valid'])


if __name__=='__main__':unittest.main()
