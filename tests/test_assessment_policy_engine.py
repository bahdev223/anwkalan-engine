from types import SimpleNamespace

from unittest import TestCase as SimpleTestCase

from anwkalan_engine.pedagogy.assessment_policy import (
    AssessmentCandidate,
    AssessmentContext,
    AssessmentPolicyEngine,
    assessment_candidates,
)


def exercise(identifier, exercise_type, *, difficulty=1, assessment_spec=None):
    return SimpleNamespace(
        id=identifier,
        exercise_type=exercise_type,
        difficulty=difficulty,
        assessment_spec=assessment_spec or {},
    )


class AssessmentPolicyEngineTest(SimpleTestCase):
    def setUp(self):
        self.engine = AssessmentPolicyEngine()

    def test_une_preuve_de_raisonnement_ne_peut_pas_etre_reduite_a_un_qcm(self):
        qcm = exercise(1, "multiple_choice")
        feuille = exercise(
            2,
            "calculation",
            difficulty=2,
            assessment_spec={
                "response_mode": "photo",
                "evaluation_mode": "vision",
                "evidence_kind": "reasoning",
                "mastery_evidence_policy": "provisional",
                "expected_duration_seconds": 600,
            },
        )

        decision = self.engine.choose(
            AssessmentContext(
                phase="independent_practice",
                required_evidence_kind="reasoning",
                mastery=0.55,
                confidence=0.6,
            ),
            assessment_candidates([qcm, feuille]),
        )

        self.assertIsNotNone(decision)
        self.assertEqual(decision.source_id, 2)
        self.assertEqual(decision.response_mode, "photo")
        self.assertEqual(decision.reason_code, "REQUIRED_EVIDENCE_KIND")

    def test_une_redaction_guidée_choisit_la_reponse_longue_et_pas_le_qcm(self):
        qcm = exercise(1, "multiple_choice")
        introduction = exercise(
            3,
            "free_response",
            difficulty=2,
            assessment_spec={
                "response_mode": "long_text",
                "evaluation_mode": "rubric",
                "evidence_kind": "writing",
                "mastery_evidence_policy": "provisional",
                "expected_duration_seconds": 480,
                "rubric": [{
                    "id": "introduction", "label": "Introduction", "max_points": 1,
                    "levels": [
                        {"id": "absent", "label": "Absente", "points": 0},
                        {"id": "present", "label": "Présente", "points": 1},
                    ],
                }],
            },
        )

        decision = self.engine.choose(
            AssessmentContext(
                phase="guided_practice",
                required_evidence_kind="writing",
                available_seconds=600,
            ),
            assessment_candidates([qcm, introduction]),
        )

        self.assertEqual(decision.source_id, 3)
        self.assertEqual(decision.evaluation_mode, "rubric")

    def test_un_controle_initial_rapide_prefere_le_deterministe(self):
        qcm = exercise(1, "multiple_choice", difficulty=1)
        redaction = exercise(2, "free_response", difficulty=1)

        decision = self.engine.choose(
            AssessmentContext(
                phase="practice",
                mastery=0.1,
                confidence=0.0,
            ),
            assessment_candidates([redaction, qcm]),
        )

        self.assertEqual(decision.source_id, 1)
        self.assertEqual(decision.reason_code, "LOW_FRICTION_CHECK")

    def test_une_mini_evaluation_refuse_la_photo_completion_only(self):
        depot = SimpleNamespace(
            id=1,
            activity_type="photograph",
            difficulty=1,
            content={
                "capability": "photograph",
                "config": {"review_mode": "completion_only"},
            },
        )
        revue = exercise(
            2,
            "free_response",
            difficulty=2,
            assessment_spec={
                "response_mode": "photo",
                "evaluation_mode": "human_review",
                "evidence_kind": "artifact",
                "mastery_evidence_policy": "verified",
            },
        )

        decision = self.engine.choose(
            AssessmentContext(
                phase="mini_assessment",
                required_evidence_kind="artifact",
                mastery=0.8,
                confidence=0.7,
            ),
            assessment_candidates([depot, revue]),
        )

        self.assertEqual(decision.source_id, 2)

    def test_une_photo_vision_hors_ligne_peut_etre_differee(self):
        feuille = exercise(
            4,
            "calculation",
            assessment_spec={
                "response_mode": "photo",
                "evaluation_mode": "vision",
                "evidence_kind": "reasoning",
                "mastery_evidence_policy": "provisional",
            },
        )

        decision = self.engine.choose(
            AssessmentContext(
                phase="independent_practice",
                required_evidence_kind="reasoning",
                offline=True,
                allow_deferred_correction=True,
            ),
            (AssessmentCandidate.from_source(feuille),),
        )

        self.assertEqual(decision.source_id, 4)
        self.assertTrue(decision.deferred_correction)

    def test_apres_des_echecs_le_moteur_change_de_modalite_si_possible(self):
        qcm = exercise(1, "multiple_choice", difficulty=1)
        texte = exercise(2, "free_response", difficulty=1)

        decision = self.engine.choose(
            AssessmentContext(
                phase="guided_practice",
                mastery=0.2,
                confidence=0.4,
                consecutive_failures=2,
                current_response_mode="single_choice",
            ),
            assessment_candidates([qcm, texte]),
        )

        self.assertEqual(decision.source_id, 2)
        self.assertEqual(decision.reason_code, "SWITCH_MODALITY_AFTER_FAILURES")
