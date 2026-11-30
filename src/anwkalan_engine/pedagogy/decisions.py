"""LearningDecisionEngine pur et partageable avec le moteur local."""

from .contracts import LearningDecisionInput, LearningDecisionOutput


PRACTICE_PHASES = {"guided_practice", "independent_practice", "mini_assessment"}


class LearningDecisionEngine:
    policy_version = "primary-mali-v1"

    @staticmethod
    def _alternative(data: LearningDecisionInput, preferred=()):
        alternatives = [
            item
            for item in data.available_activities
            if item.id != data.current_activity
            and item.capability != data.current_capability
        ]
        for capability in preferred:
            match = next(
                (item for item in alternatives if item.capability == capability),
                None,
            )
            if match:
                return match
        return alternatives[0] if alternatives else None

    def decide(self, data: LearningDecisionInput) -> LearningDecisionOutput:
        if data.outcome == "failure":
            if data.last_error == "COUNT_DUPLICATED_OBJECT":
                alternative = self._alternative(data, ("choice", "match"))
                if data.consecutive_failures >= 2 and alternative:
                    return LearningDecisionOutput(
                        decision="SWITCH_ACTIVITY_TYPE",
                        reason_code="REPEATED_COUNTING_ERROR",
                        reason="L'objet est compté plusieurs fois : passer à une activité plus guidée.",
                        target_capability=alternative.capability,
                        target_activity=alternative.id,
                        difficulty_delta=-1,
                        hint_id="count-each-object-once",
                        policy_version=self.policy_version,
                    )
                return LearningDecisionOutput(
                    decision="GIVE_HINT",
                    reason_code="COUNTING_OBJECT_TWICE",
                    reason="L'objet est compté plusieurs fois : guider le comptage un par un.",
                    target_capability=data.current_capability or None,
                    target_activity=data.current_activity,
                    hint_id="count-each-object-once",
                    policy_version=self.policy_version,
                )

            if data.consecutive_failures <= 1:
                return LearningDecisionOutput(
                    decision="RETRY",
                    reason_code="FIRST_FAILURE",
                    reason="Premier échec : reformuler puis réessayer.",
                    target_capability=data.current_capability or None,
                    target_activity=data.current_activity,
                    policy_version=self.policy_version,
                )
            if data.consecutive_failures == 2:
                return LearningDecisionOutput(
                    decision="GIVE_HINT",
                    reason_code="SECOND_FAILURE",
                    reason="Deuxième échec : donner un indice validé.",
                    target_capability=data.current_capability or None,
                    target_activity=data.current_activity,
                    policy_version=self.policy_version,
                )
            alternative = self._alternative(data)
            if alternative:
                return LearningDecisionOutput(
                    decision="SWITCH_ACTIVITY_TYPE",
                    reason_code="PERSISTENT_FAILURE",
                    reason="Échecs persistants : changer de modalité.",
                    target_capability=alternative.capability,
                    target_activity=alternative.id,
                    difficulty_delta=-1,
                    policy_version=self.policy_version,
                )
            return LearningDecisionOutput(
                decision="SHOW_EXAMPLE",
                reason_code="PERSISTENT_FAILURE_NO_ALTERNATIVE",
                reason="Échecs persistants sans alternative installée : montrer un exemple validé.",
                target_capability=data.current_capability or None,
                target_activity=data.current_activity,
                policy_version=self.policy_version,
            )

        if data.phase in {"observation", "demonstration", "discovery"}:
            return LearningDecisionOutput(
                decision="NEXT_ACTIVITY",
                reason_code="DEMONSTRATION_IS_NOT_MASTERY",
                reason="Démonstration terminée : passer à la pratique sans déclarer la maîtrise.",
                policy_version=self.policy_version,
            )
        if data.progression_status == "PROVISIONAL":
            return LearningDecisionOutput(
                decision="ASSESS",
                reason_code="PROVISIONAL_MASTERY",
                reason="Maîtrise provisoire : vérifier par une mini-évaluation.",
                policy_version=self.policy_version,
            )
        if data.progression_status == "ACQUIRED":
            return LearningDecisionOutput(
                decision="NEXT_COMPETENCY",
                reason_code="COMPETENCY_ACQUIRED",
                reason="Compétence acquise : avancer vers la compétence suivante.",
                policy_version=self.policy_version,
            )
        return LearningDecisionOutput(
            decision="NEXT_ACTIVITY",
            reason_code="SUCCESS_NEEDS_MORE_EVIDENCE",
            reason="Réussite enregistrée : chercher une autre preuve sur la même compétence.",
            policy_version=self.policy_version,
        )


def decide_next_action(payload):
    """Entrée/sortie dictionnaire utilisée par les fixtures communes."""

    data = LearningDecisionInput.from_payload(payload)
    return LearningDecisionEngine().decide(data).as_payload()
