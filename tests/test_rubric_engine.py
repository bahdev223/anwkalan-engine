from unittest import TestCase as SimpleTestCase

from anwkalan_engine.pedagogy.assessment import (
    AssessmentSpec,
    EvaluationMode,
    EvidenceKind,
    MasteryEvidencePolicy,
    ResponseMode,
)
from anwkalan_engine.pedagogy.rubric import RubricEngine, RubricJudgment, validate_rubric


def dissertation_intro_rubric():
    return (
        {
            "id": "contextualisation",
            "label": "Contextualisation",
            "max_points": 1,
            "competency": "dissertation.introduction.context",
            "levels": [
                {"id": "absent", "label": "Absente", "points": 0},
                {"id": "present", "label": "Pertinente", "points": 1},
            ],
        },
        {
            "id": "comprehension",
            "label": "Compréhension du sujet",
            "max_points": 2,
            "competency": "dissertation.introduction.subject",
            "levels": [
                {"id": "hors_sujet", "label": "Hors sujet", "points": 0},
                {"id": "partielle", "label": "Partielle", "points": 1},
                {"id": "precise", "label": "Précise", "points": 2},
            ],
        },
        {
            "id": "definition",
            "label": "Définition des termes",
            "max_points": 2,
            "competency": "dissertation.introduction.terms",
            "levels": [
                {"id": "absente", "label": "Absente", "points": 0},
                {"id": "partielle", "label": "Partielle", "points": 1},
                {"id": "precise", "label": "Précise", "points": 2},
            ],
        },
        {
            "id": "problematique",
            "label": "Problématique",
            "max_points": 3,
            "competency": "dissertation.introduction.problematic",
            "levels": [
                {
                    "id": "absente",
                    "label": "Absente",
                    "points": 0,
                    "misconception_code": "DISSERTATION.PROBLEMATIC.MISSING",
                },
                {
                    "id": "descriptive",
                    "label": "Descriptive",
                    "points": 1,
                    "feedback": "Fais apparaître une vraie tension dans la question directrice.",
                    "misconception_code": "DISSERTATION.PROBLEMATIC.DESCRIPTIVE",
                },
                {"id": "pertinente", "label": "Pertinente mais partielle", "points": 2},
                {"id": "forte", "label": "Claire et problématisée", "points": 3},
            ],
        },
        {
            "id": "annonce_plan",
            "label": "Annonce du plan",
            "max_points": 2,
            "competency": "dissertation.introduction.plan",
            "levels": [
                {"id": "absente", "label": "Absente", "points": 0},
                {"id": "floue", "label": "Floue", "points": 1},
                {"id": "claire", "label": "Claire", "points": 2},
            ],
        },
    )


def spec():
    return AssessmentSpec(
        response_mode=ResponseMode.LONG_TEXT,
        evaluation_mode=EvaluationMode.RUBRIC,
        evidence_kind=EvidenceKind.WRITING,
        difficulty=2,
        expected_duration_seconds=480,
        mastery_evidence_policy=MasteryEvidencePolicy.PROVISIONAL,
        pass_score_ratio=0.6,
        minimum_confidence=0.65,
        rubric=dissertation_intro_rubric(),
    )


def judgments():
    return [
        {
            "criterion_id": "contextualisation",
            "level_id": "present",
            "evidence": "L'élève introduit la fonction de la littérature.",
            "confidence": 0.92,
        },
        {
            "criterion_id": "comprehension",
            "level_id": "precise",
            "evidence": "La réponse distingue utilité et finalité esthétique.",
            "confidence": 0.91,
        },
        {
            "criterion_id": "definition",
            "level_id": "partielle",
            "evidence": "Le terme utile est défini mais littérature reste implicite.",
            "confidence": 0.84,
        },
        {
            "criterion_id": "problematique",
            "level_id": "descriptive",
            "evidence": "La question reformule le sujet sans opposition claire.",
            "confidence": 0.88,
        },
        {
            "criterion_id": "annonce_plan",
            "level_id": "claire",
            "evidence": "Deux axes distincts sont annoncés.",
            "confidence": 0.90,
        },
    ]


class RubricEngineTest(SimpleTestCase):
    def test_dissertation_est_notee_par_niveaux_valides_et_pas_note_libre(self):
        result = RubricEngine().evaluate(
            spec=spec(),
            judgments=judgments(),
            observed="Introduction de l'élève",
            measured_by="ai_assisted",
        )

        self.assertEqual(result.status, "passed")
        self.assertTrue(result.passed)
        self.assertEqual(result.score, 7.0)
        self.assertEqual(result.max_score, 10.0)
        self.assertEqual(len(result.criteria), 5)
        self.assertEqual(
            result.misconceptions,
            ("DISSERTATION.PROBLEMATIC.DESCRIPTIVE",),
        )
        self.assertIn("vraie tension", result.feedback)
        self.assertEqual(len(result.competency_evidence), 5)
        self.assertEqual(result.response_mode, ResponseMode.LONG_TEXT)
        self.assertEqual(result.evaluation_mode, EvaluationMode.RUBRIC)

    def test_un_jugement_ne_peut_pas_injecter_une_note(self):
        with self.assertRaisesRegex(ValueError, "attribuer directement une note"):
            RubricJudgment.from_payload(
                {
                    "criterion_id": "problematique",
                    "level_id": "descriptive",
                    "evidence": "Reformulation du sujet.",
                    "confidence": 0.9,
                    "score": 3,
                }
            )

    def test_un_jugement_sans_preuve_textuelle_est_refuse(self):
        with self.assertRaisesRegex(ValueError, "preuve textuelle"):
            RubricJudgment.from_payload(
                {
                    "criterion_id": "problematique",
                    "level_id": "descriptive",
                    "evidence": "",
                    "confidence": 0.9,
                }
            )

    def test_un_niveau_inconnu_est_refuse(self):
        rows = judgments()
        rows[3] = {
            **rows[3],
            "level_id": "niveau_invente",
        }
        with self.assertRaisesRegex(ValueError, "absent du critère"):
            RubricEngine().evaluate(spec=spec(), judgments=rows)

    def test_un_critere_obligatoire_manquant_demande_une_revue(self):
        rows = [item for item in judgments() if item["criterion_id"] != "problematique"]
        result = RubricEngine().evaluate(spec=spec(), judgments=rows)

        self.assertEqual(result.status, "review_needed")
        self.assertFalse(result.passed)
        self.assertEqual(result.competency_evidence, ())
        problematique = next(item for item in result.criteria if item["id"] == "problematique")
        self.assertEqual(problematique["status"], "missing")

    def test_une_confiance_ia_trop_basse_ne_devient_pas_une_note_finale(self):
        rows = judgments()
        rows[0] = {**rows[0], "confidence": 0.3}
        result = RubricEngine().evaluate(
            spec=spec(),
            judgments=rows,
            measured_by="ai_assisted",
        )

        self.assertEqual(result.status, "review_needed")
        self.assertFalse(result.passed)
        self.assertEqual(result.confidence, 0.3)
        self.assertEqual(result.competency_evidence, ())

    def test_une_revue_humaine_peut_valider_meme_sans_confiance_modele(self):
        rows = [{**item, "confidence": 0.0} for item in judgments()]
        result = RubricEngine().evaluate(
            spec=spec(),
            judgments=rows,
            measured_by="human_review",
        )

        self.assertEqual(result.status, "passed")
        self.assertTrue(result.passed)

    def test_rubrique_invalide_sans_niveau_zero_et_maximum(self):
        bad = (
            {
                "id": "problematique",
                "label": "Problématique",
                "max_points": 3,
                "levels": [
                    {"id": "faible", "label": "Faible", "points": 1},
                    {"id": "moyenne", "label": "Moyenne", "points": 2},
                ],
            },
        )
        with self.assertRaisesRegex(ValueError, "niveau à 0"):
            validate_rubric(bad)
