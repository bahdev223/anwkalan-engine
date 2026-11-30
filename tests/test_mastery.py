"""Le moteur de maîtrise, éprouvé sur ce qui le rendrait faux.

Un score de maîtrise erroné ne plante rien. Il affiche un chiffre crédible,
l'élève le croit, et il découvre l'erreur le jour de l'examen. C'est
pourquoi ces règles se testent une par une plutôt qu'à travers un écran.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from unittest import TestCase as SimpleTestCase

from anwkalan_engine.pedagogy.maitrise import (
    PLANCHER_RETENTION,
    confiance,
    etat,
    facteur_de_retention,
    poids_de_difficulte,
    poids_de_nouveaute,
    prochaine_revision,
    score_affiche,
    score_effectif,
)

MAINTENANT = datetime(2026, 9, 1, 12, 0, tzinfo=timezone.utc)


class DifficulteTests(SimpleTestCase):
    def test_une_question_difficile_vaut_plus_qu_une_facile(self):
        """Les compter pareil laisse acquérir une notion sur le plus simple."""
        self.assertGreater(poids_de_difficulte("difficile"), poids_de_difficulte("facile"))

    def test_une_difficulte_inconnue_ne_penalise_ni_ne_recompense(self):
        # Traiter l'inconnu comme difficile permettrait de gonfler un score
        # en omettant simplement le champ.
        self.assertEqual(poids_de_difficulte(None), Decimal("1.000"))
        self.assertEqual(poids_de_difficulte("n'importe quoi"), Decimal("1.000"))

    def test_la_casse_et_les_espaces_ne_changent_rien(self):
        self.assertEqual(poids_de_difficulte("  DIFFICILE "), poids_de_difficulte("difficile"))


class NouveauteTests(SimpleTestCase):
    def test_une_premiere_reussite_prouve_plus_qu_une_repetition(self):
        """Refaire un exercice vu mesure la mémoire de cet exercice."""
        self.assertGreater(poids_de_nouveaute(1), poids_de_nouveaute(3))

    def test_ne_pas_savoir_n_est_pas_une_premiere_fois(self):
        """Le defaut doit etre neutre, pas genereux.

        Une version precedente prenait 1 par defaut : le bonus de nouveaute
        s'appliquait donc a **toute** tentative, y compris depuis les
        appelants qui n'ont aucun historique par activite — alors que la
        docstring affirmait que la fonction n'etait pas branchee.
        """
        self.assertEqual(poids_de_nouveaute(None), Decimal("1.000"))

    def test_une_repetition_compte_quand_meme(self):
        # Elle compte moins, elle ne compte pas zéro : réviser reste utile.
        self.assertGreater(poids_de_nouveaute(5), Decimal("0"))


class ScoreEffectifTests(SimpleTestCase):
    def test_les_indices_penalisent(self):
        avec = score_effectif(Decimal("1.0"), indices=2, penalite_indice=Decimal("0.5"))
        sans = score_effectif(Decimal("1.0"), indices=0, penalite_indice=Decimal("0.5"))
        self.assertLess(avec, sans)

    def test_le_score_ne_depasse_jamais_un(self):
        """Sans borne, trois questions difficiles dépasseraient 100 %."""
        maximum = score_effectif(Decimal("1.0"), difficulte="difficile", numero_tentative=1)
        self.assertLessEqual(maximum, Decimal("1.000"))

    def test_les_indices_penalisent_meme_un_sans_faute(self):
        """Le plafond ne doit pas effacer l'aide recue.

        Avec la penalite appliquee avant le plafond, une bonne reponse
        trouvee avec trois indices ressortait a 1,000 exactement comme une
        bonne reponse trouvee seul : les bonus poussaient au-dessus de 1 et
        le plafond ramenait les deux au meme chiffre.
        """
        avec = score_effectif(
            Decimal("1.0"), difficulte="difficile", indices=3,
            numero_tentative=1, penalite_indice=Decimal("0.850"),
        )
        self.assertLess(avec, Decimal("1.000"))

    def test_un_echec_reste_un_echec_meme_sur_une_question_difficile(self):
        self.assertEqual(score_effectif(Decimal("0"), difficulte="difficile"), Decimal("0.000"))

    def test_un_score_illisible_ne_fait_pas_tomber_le_calcul(self):
        self.assertEqual(score_effectif(None), Decimal("0.000"))


class RetentionTests(SimpleTestCase):
    def test_sans_temps_ecoule_le_score_est_intact(self):
        self.assertEqual(facteur_de_retention(0), Decimal("1.000"))

    def test_le_score_fond_avec_le_temps(self):
        """85 % obtenu il y a trois mois n'est pas 85 %."""
        self.assertLess(facteur_de_retention(90), facteur_de_retention(7))

    def test_la_decroissance_ne_tombe_jamais_a_zero(self):
        # Un élève qui a su ne redevient pas ignorant : il a besoin d'un
        # rappel, pas d'un réapprentissage complet.
        self.assertGreaterEqual(facteur_de_retention(3650), PLANCHER_RETENTION)

    def test_elle_est_monotone(self):
        valeurs = [facteur_de_retention(j) for j in (0, 7, 14, 30, 60, 120)]
        self.assertEqual(valeurs, sorted(valeurs, reverse=True))

    def test_le_score_affiche_tient_compte_du_temps(self):
        vieux = score_affiche(Decimal("0.900"), MAINTENANT - timedelta(days=120), MAINTENANT)
        frais = score_affiche(Decimal("0.900"), MAINTENANT - timedelta(days=1), MAINTENANT)
        self.assertLess(vieux, frais)
        self.assertLess(vieux, Decimal("0.900"))

    def test_sans_date_de_pratique_on_n_invente_pas_de_decroissance(self):
        self.assertEqual(score_affiche(Decimal("0.800"), None, MAINTENANT), Decimal("0.800"))

    def test_une_date_future_ne_gonfle_pas_le_score(self):
        # Une horloge de téléphone en avance ne doit pas récompenser.
        futur = score_affiche(Decimal("0.800"), MAINTENANT + timedelta(days=5), MAINTENANT)
        self.assertLessEqual(futur, Decimal("0.800"))


class ConfianceTests(SimpleTestCase):
    def test_peu_de_tentatives_donne_peu_de_confiance(self):
        self.assertLess(confiance(2), confiance(10))

    def test_une_seule_difficulte_affrontee_abaisse_la_confiance(self):
        """On ne sait pas si l'élève tient au-delà de ce qu'il a déjà vu."""
        self.assertLess(confiance(10, difficultes_vues=1), confiance(10, difficultes_vues=3))

    def test_un_long_silence_abaisse_la_confiance(self):
        self.assertLess(
            confiance(10, difficultes_vues=3, jours_depuis_derniere=120),
            confiance(10, difficultes_vues=3, jours_depuis_derniere=1),
        )

    def test_la_confiance_reste_entre_zero_et_un(self):
        self.assertLessEqual(confiance(1000, difficultes_vues=9), Decimal("1.000"))
        self.assertGreaterEqual(confiance(0), Decimal("0.000"))


class EtatTests(SimpleTestCase):
    def test_les_cinq_etats_de_la_consigne(self):
        self.assertEqual(etat(Decimal("0.90"))[0], "solide")
        self.assertEqual(etat(Decimal("0.75"))[0], "acquis")
        self.assertEqual(etat(Decimal("0.60"))[0], "en_progression")
        self.assertEqual(etat(Decimal("0.30"))[0], "fragile")
        self.assertEqual(etat(Decimal("0.10"))[0], "a_decouvrir")

    def test_le_mot_maitrise_n_est_jamais_employe(self):
        """La consigne l'interdit tant que le calcul est incomplet.

        Il manque encore la réussite sur différentes formulations : aucune
        activité ne déclare la sienne, et l'inventer produirait un chiffre
        crédible et faux.
        """
        for score in ("0.95", "0.75", "0.55", "0.30", "0.05"):
            _, libelle = etat(Decimal(score))
            self.assertNotIn("aîtris", libelle)

    def test_un_score_peu_fiable_est_annonce_comme_tel(self):
        _, libelle = etat(Decimal("0.90"), confiance_=Decimal("0.20"))
        self.assertIn("à confirmer", libelle)

    def test_un_score_fiable_est_affirme_sans_reserve(self):
        _, libelle = etat(Decimal("0.90"), confiance_=Decimal("0.80"))
        self.assertEqual(libelle, "Solide")


class RevisionTests(SimpleTestCase):
    def test_une_notion_solide_revient_plus_tard_qu_une_notion_fragile(self):
        """C'est le principe de la répétition espacée."""
        solide = prochaine_revision(MAINTENANT, Decimal("0.90"))
        fragile = prochaine_revision(MAINTENANT, Decimal("0.30"))
        self.assertGreater(solide, fragile)

    def test_l_espacement_ne_depasse_jamais_le_reglage(self):
        """La règle administrable est un plafond, pas une suggestion.

        Une première version doublait la valeur pour les notions solides :
        un administrateur qui réglait trois jours en obtenait six, sans que
        rien ne le lui dise. Le réglage devenait décoratif.
        """
        for score in ("0.95", "0.75", "0.55", "0.10"):
            echeance = prochaine_revision(MAINTENANT, Decimal(score), 3)
            self.assertLessEqual(echeance - MAINTENANT, timedelta(days=3))

    def test_une_notion_fragile_revient_vite(self):
        self.assertLessEqual(
            prochaine_revision(MAINTENANT, Decimal("0.20")) - MAINTENANT,
            timedelta(days=3),
        )
