from django.test import SimpleTestCase

from skills import scoring


class LevelTest(SimpleTestCase):
    def test_14_points_is_b1_and_13_is_a2(self):
        self.assertEqual(scoring.level_for_points(14), 3)
        self.assertEqual(scoring.level_for_points(13), 2)

    def test_all_thresholds(self):
        expected = {0: None, 1: None, 2: 1, 7: 1, 8: 2, 13: 2, 13.5: 2, 14: 3, 20: 3, 21: 4, 25: 4}
        for points, level in expected.items():
            with self.subTest(points=points):
                self.assertEqual(scoring.level_for_points(points), level)

    def test_test_has_10_questions_and_25_points(self):
        self.assertEqual(scoring.QUESTIONS_PER_TEST, 10)
        self.assertEqual(scoring.MAX_POINTS, 25)


class ScoreTest(SimpleTestCase):
    def test_assign_three_of_four_is_075(self):
        data = {"answer": {"a": 1, "b": 2, "c": 3, "d": 0}}
        self.assertEqual(scoring.score_assign(data, {"a": 1, "b": 2, "c": 3, "d": 1}), 0.75)
        self.assertEqual(scoring.question_points(2, 0.75), 1.5)

    def test_assign_empty_and_partial(self):
        data = {"answer": {"1": 2, "2": 3, "3": 0, "4": 1}}
        self.assertEqual(scoring.score_assign(data, {}), 0)
        self.assertEqual(scoring.score_assign(data, {"1": 2}), 0.25)
        self.assertEqual(scoring.score_assign(data, {"1": 2, "2": 3, "3": 0, "4": 1}), 1)

    def test_choice_needs_all_correct(self):
        data = {"correct": [0, 2]}
        self.assertEqual(scoring.score_choice(data, [0, 2]), 1)
        self.assertEqual(scoring.score_choice(data, [0]), 0)
        self.assertEqual(scoring.score_choice(data, [0, 1, 2]), 0)
        self.assertEqual(scoring.score_choice({"correct": 1}, [1]), 1)
        self.assertEqual(scoring.score_choice(data, []), 0)

    def test_number_with_tolerance_and_comma(self):
        self.assertEqual(scoring.score_number({"value": 30, "tolerance": 0}, "30"), 1)
        self.assertEqual(scoring.score_number({"value": 30, "tolerance": 0}, "30,0"), 1)
        self.assertEqual(scoring.score_number({"value": 30, "tolerance": 0}, "31"), 0)
        self.assertEqual(scoring.score_number({"value": 2.5, "tolerance": 0.1}, "2,58"), 1)
        self.assertEqual(scoring.score_number({"value": 30}, "abc"), 0)

    def test_total_points_rounds(self):
        self.assertEqual(scoring.total_points([(1, 1), (2, 0.75), (4, 0.5)]), 4.5)


class TrustTest(SimpleTestCase):
    def test_without_proctor_max_70(self):
        self.assertEqual(scoring.trust_score(10, 0, False), 70)

    def test_formula(self):
        # Dilnoza: suhbat 8, tabdan chiqmagan, OTM nazoratida.
        self.assertEqual(scoring.trust_score(8, 0, True), 90)
        self.assertEqual(scoring.trust_score(None, 1, False), 10)
        self.assertEqual(scoring.trust_score(None, 3, True), 30)

    def test_interview_never_raises_level(self):
        self.assertEqual(scoring.final_level(3, None), 3)
        self.assertEqual(scoring.final_level(3, 10), 3)
        self.assertEqual(scoring.final_level(3, 3), 2)
        self.assertIsNone(scoring.final_level(1, 0))
