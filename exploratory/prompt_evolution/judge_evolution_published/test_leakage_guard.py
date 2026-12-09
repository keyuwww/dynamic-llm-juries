import unittest
from leakage_guard import components, assert_disjoint


def row(qid, question, answer, bench='bff', **extra):
    return dict(bench=bench, qid=qid, conv=[dict(role='user', content=question),
                dict(role='assistant', content=answer)], **extra)


class LeakageTests(unittest.TestCase):
    def test_source_groups_and_transitive_duplicates(self):
        rows = [row('1', 'Q1', 'A1'), row('1', 'Q2', 'A2'),
                row('2', 'Q3', '  a2  ', bench='mtb')]
        self.assertEqual(components(rows), [[0, 1, 2]])

    def test_normalized_question_across_benchmarks(self):
        with self.assertRaisesRegex(ValueError, 'question'):
            assert_disjoint({'search': [row('1', 'Compute  ５', 'A')],
                             'test': [row('2', 'compute 5', 'B', bench='mtb')]})

    def test_previous_turn_and_reference_leaks(self):
        first = row('1', 'First', 'Shared answer')
        later = row('2', 'Other', 'Other answer')
        later['conv'] += [dict(role='user', content='Follow up'),
                          dict(role='assistant', content='Shared answer')]
        for other in [later, row('3', 'Third', 'Third answer', ref='shared answer')]:
            with self.assertRaisesRegex(ValueError, 'answer'):
                assert_disjoint({'search': [first], 'validation': [other]})

    def test_short_answers_also_link_and_numbers_stay_distinct(self):
        self.assertEqual(components([row('1', 'Q1', 'Yes'), row('2', 'Q2', 'yes')]), [[0, 1]])
        self.assertTrue(assert_disjoint({'search': [row('1', 'Value 5', '5')],
                                       'test': [row('2', 'Value 6', '6') ]})['passed'])

    def test_missing_source_fails_closed(self):
        with self.assertRaises(ValueError):
            components([row(None, 'Q', 'A')])


if __name__ == '__main__':
    unittest.main()
