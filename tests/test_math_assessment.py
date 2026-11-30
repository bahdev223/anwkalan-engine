from types import SimpleNamespace

from unittest import TestCase as SimpleTestCase

from anwkalan_engine.pedagogy.math_assessment import _step_matches, equivalent_math, evaluate_math_work


class MathAssessmentTest(SimpleTestCase):
    def test_unequal_mathematical_steps_do_not_match_by_word_overlap(self):
        for expected, observed in (
            ("sqrt(8)+sqrt(18)", "sqrt(8)-sqrt(18)"),
            ("x+2=5", "x-2=5"),
            ("2*x+3", "2*x-3"),
            ("abc+def+ghi", "abc-def+ghi"),
            ("Le résultat est x+2=5", "Le résultat est x-2=5"),
        ):
            with self.subTest(expected=expected, observed=observed):
                self.assertFalse(_step_matches(expected, observed))

    def test_prose_steps_keep_word_overlap_matching(self):
        for expected, observed in (
            (
                "Utiliser une identité remarquable pour développer",
                "Développer en utilisant une identité remarquable pour calculer",
            ),
            ("Ajouter les termes semblables", "Les termes semblables sont à ajouter"),
        ):
            with self.subTest(expected=expected):
                self.assertTrue(_step_matches(expected, observed))

    def test_numeric_radical_answer_and_steps_receive_full_credit(self):
        exercise = SimpleNamespace(
            id=4,
            exercise_type="calculation",
            difficulty=2,
            competency_id=None,
            assessment_spec={
                "response_mode": "math_expression",
                "evaluation_mode": "symbolic_math",
                "evidence_kind": "reasoning",
                "pass_score_ratio": 0.7,
                "expected_steps": [{"expression": "sqrt(50)"}],
            },
            solution=SimpleNamespace(solution="5√2", steps=[], explanation=""),
        )
        result = evaluate_math_work(
            exercise,
            final_answer="√50",
            observed_steps=[{"expression": "sqrt(2)*5"}],
        )
        self.assertTrue(result.passed)
        self.assertEqual(result.score, 1.0)
        self.assertEqual(result.misconceptions, ())

    def test_equivalences_polynomiales_simples(self):
        self.assertTrue(equivalent_math("2(x-1)^2-1", "2*x^2-4*x+1"))
        self.assertTrue(equivalent_math("x=2", "2*x=4"))
        self.assertTrue(equivalent_math("1/2", "0.5"))
        self.assertFalse(equivalent_math("x=2", "x=3"))

    def test_resultat_et_etapes_sont_notes_par_le_moteur(self):
        exercise = SimpleNamespace(
            id=1,
            exercise_type="calculation",
            difficulty=2,
            competency_id=None,
            assessment_spec={
                "response_mode": "photo",
                "evaluation_mode": "vision",
                "evidence_kind": "reasoning",
                "mastery_evidence_policy": "provisional",
                "pass_score_ratio": 0.7,
                "minimum_confidence": 0.65,
                "expected_steps": [
                    {"expression": "2(x^2-2x)+1"},
                    {"expression": "2((x-1)^2-1)+1"},
                    {"expression": "2(x-1)^2-1"},
                ],
            },
            solution=SimpleNamespace(
                solution="2(x-1)^2-1",
                steps=[],
                explanation="Bonne mise sous forme canonique.",
            ),
        )

        result = evaluate_math_work(
            exercise,
            final_answer="2*x^2-4*x+1",
            observed_steps=[
                {"index": 1, "text": "2(x^2-2x)+1"},
                {"index": 2, "text": "2((x-1)^2-1)+1"},
                {"index": 3, "text": "2(x-1)^2-1"},
            ],
            confidence=0.91,
            measured_by="vision_math",
        )

        self.assertTrue(result.passed)
        self.assertEqual(result.status, "passed")
        self.assertEqual(result.score, 1.0)
        self.assertEqual(result.misconceptions, ())
        self.assertEqual(len(result.detected_steps), 3)

    def test_erreur_finale_apres_bonne_methode_est_diagnostiquable(self):
        exercise = SimpleNamespace(
            id=2,
            exercise_type="calculation",
            difficulty=2,
            competency_id=None,
            assessment_spec={
                "response_mode": "photo",
                "evaluation_mode": "vision",
                "evidence_kind": "reasoning",
                "mastery_evidence_policy": "provisional",
                "pass_score_ratio": 0.7,
                "minimum_confidence": 0.6,
                "expected_steps": [{"expression": "x+2=5"}, {"expression": "x=3"}],
            },
            solution=SimpleNamespace(
                solution="x=3",
                steps=[],
                explanation="",
            ),
        )
        result = evaluate_math_work(
            exercise,
            final_answer="x=4",
            observed_steps=[{"index": 1, "text": "x+2=5"}],
            confidence=0.9,
            measured_by="vision_math",
        )
        self.assertFalse(result.passed)
        self.assertIn("MATH_ARITHMETIC_SLIP", result.misconceptions)
        self.assertIn("MATH_METHOD_STEP_MISSING", result.misconceptions)

    def test_confiance_vision_insuffisante_demande_revue(self):
        exercise = SimpleNamespace(
            id=3,
            exercise_type="calculation",
            difficulty=1,
            competency_id=None,
            assessment_spec={
                "response_mode": "photo",
                "evaluation_mode": "vision",
                "evidence_kind": "reasoning",
                "mastery_evidence_policy": "provisional",
                "minimum_confidence": 0.8,
            },
            solution=SimpleNamespace(solution="4", steps=[], explanation=""),
        )
        result = evaluate_math_work(
            exercise,
            final_answer="4",
            confidence=0.5,
            measured_by="vision_math",
        )
        self.assertEqual(result.status, "review_needed")
        self.assertFalse(result.passed)

