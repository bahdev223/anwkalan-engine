from types import SimpleNamespace

from unittest import TestCase as SimpleTestCase

from anwkalan_engine.pedagogy.assessment import (
    EvaluationMode,
    EvidenceKind,
    MasteryEvidencePolicy,
    ResponseMode,
    assessment_spec_for,
    requires_process_evidence,
)
from anwkalan_engine.pedagogy.evaluation import evaluate_activity_attempt


class AssessmentContractTest(SimpleTestCase):
    def test_qcm_historique_reste_deterministe(self):
        exercise = SimpleNamespace(
            exercise_type="multiple_choice",
            difficulty=2,
            assessment_spec={},
        )

        spec = assessment_spec_for(exercise)

        self.assertEqual(spec.response_mode, ResponseMode.SINGLE_CHOICE)
        self.assertEqual(spec.evaluation_mode, EvaluationMode.DETERMINISTIC)
        self.assertEqual(spec.evidence_kind, EvidenceKind.ANSWER)
        self.assertEqual(
            spec.mastery_evidence_policy,
            MasteryEvidencePolicy.VERIFIED,
        )
        self.assertFalse(requires_process_evidence(spec))

    def test_reponse_libre_exige_une_preuve_de_redaction(self):
        exercise = SimpleNamespace(
            exercise_type="free_response",
            difficulty=2,
            assessment_spec={},
        )

        spec = assessment_spec_for(exercise)

        self.assertEqual(spec.response_mode, ResponseMode.LONG_TEXT)
        self.assertEqual(spec.evaluation_mode, EvaluationMode.STRUCTURED)
        self.assertEqual(spec.evidence_kind, EvidenceKind.WRITING)
        self.assertTrue(requires_process_evidence(spec))

    def test_un_exercice_peut_exiger_une_photo_et_une_correction_vision(self):
        exercise = SimpleNamespace(
            exercise_type="calculation",
            difficulty=3,
            assessment_spec={
                "response_mode": "photo",
                "evaluation_mode": "vision",
                "evidence_kind": "reasoning",
                "expected_duration_seconds": 600,
                "mastery_evidence_policy": "provisional",
                "expected_steps": ["mise en équation", "calcul", "vérification"],
            },
        )

        spec = assessment_spec_for(exercise)

        self.assertEqual(spec.response_mode, ResponseMode.PHOTO)
        self.assertEqual(spec.evaluation_mode, EvaluationMode.VISION)
        self.assertEqual(spec.evidence_kind, EvidenceKind.REASONING)
        self.assertEqual(spec.expected_duration_seconds, 600)
        self.assertEqual(len(spec.expected_steps), 3)
        self.assertTrue(requires_process_evidence(spec))

    def test_photo_depot_simple_ne_produit_pas_de_maitrise(self):
        activity = SimpleNamespace(
            activity_type="photograph",
            difficulty=1,
            content={
                "capability": "photograph",
                "config": {
                    "review_mode": "completion_only",
                    "instructions": "Montre ton cahier.",
                },
            },
        )

        spec = assessment_spec_for(activity)

        self.assertEqual(spec.response_mode, ResponseMode.PHOTO)
        self.assertEqual(spec.evaluation_mode, EvaluationMode.COMPLETION_ONLY)
        self.assertEqual(
            spec.mastery_evidence_policy,
            MasteryEvidencePolicy.NONE,
        )

    def test_evaluation_existante_produit_le_resultat_canonique_v2(self):
        activity = SimpleNamespace(
            activity_type="count",
            difficulty=2,
            content={
                "capability": "count_objects",
                "config": {"quantity": 4, "object_label": "mangue"},
                "expected_answer": "4",
            },
        )

        result = evaluate_activity_attempt(
            activity,
            {
                "answer": 4,
                "counted_object_ids": ["m1", "m2", "m2", "m3"],
            },
        )

        self.assertFalse(result.passed)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.response_mode, ResponseMode.NUMERIC)
        self.assertEqual(result.evaluation_mode, EvaluationMode.DETERMINISTIC)
        self.assertEqual(result.misconceptions, ("COUNT_DUPLICATED_OBJECT",))
        self.assertEqual(len(result.detected_steps), 4)
        self.assertEqual(result.confidence, 1.0)
