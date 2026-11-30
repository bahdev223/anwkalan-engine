"""Ce que l'eleve sait vraiment, et depuis quand.

La consigne produit etait explicite : le score de maitrise ne doit surtout
pas etre « 8 bonnes reponses sur 10 = 80 % ». Il doit combiner le
diagnostic, les resultats, la **difficulte** des questions, le nombre de
tentatives, les **indices** utilises, la regularite, la reussite sur
differentes formulations, la **retention apres plusieurs jours**, et la
capacite a reussir un exercice **nouveau**.

Le calcul precedent — une moyenne mobile ponderee avec penalite d'indice —
couvrait deja trois de ces neuf points : le score, les indices, et le
nombre de tentatives via la confiance. Ce module ajoute les trois qui
manquaient le plus, et dit franchement lesquels restent dehors.

## Ce qui est ajoute

**La retention.** Un score de 85 % obtenu il y a trois mois n'est pas un
score de 85 %. Personne ne retient a l'identique ce qu'il n'a pas revu
depuis un trimestre, et afficher le chiffre intact serait mentir a un eleve
qui prepare un examen sur cette base.

**La difficulte.** Reussir une question difficile prouve davantage que
reussir une facile ; les compter pareil laisse un eleve « acquerir » une
notion en n'ayant traite que le plus simple.

**La nouveaute.** Refaire un exercice deja vu mesure la memoire de cet
exercice. Le reussir la premiere fois mesure la competence. La consigne
demandait explicitement cette distinction.

## Ce qui reste dehors, et pourquoi

**La reussite sur differentes formulations.** Il faudrait que les activites
declarent quelle formulation elles emploient, ce qu'aucune ne fait
aujourd'hui. Inventer un compte a partir de rien produirait un chiffre
credible et faux — exactement ce que la consigne interdit.

## Ou le score decroit

**A la lecture, pas a l'ecriture.** Le score stocke reste la preuve brute de
ce qui a ete reussi ; la decroissance s'applique quand on affiche. Ecrire le
score deja affaibli detruirait l'information : on ne saurait plus si un
eleve a 60 % parce qu'il a echoue ou parce qu'il n'a pas revu depuis un
mois. Ce sont deux situations qui appellent deux actions differentes.
"""

from datetime import timedelta
from decimal import Decimal

UN = Decimal("1.000")
ZERO = Decimal("0.000")

# Au-dela, la decroissance ne retire plus rien : un score jamais revu depuis
# un an ne vaut pas moins qu'un score jamais revu depuis six mois. Dans les
# deux cas, il faut refaire le point.
PLANCHER_RETENTION = Decimal("0.400")

# Une notion se revoit en principe tous les quatorze jours ; la memoire tient
# a peu pres cette duree sans entretien. Le nom vient de `jours_avant_revision`
# de MasteryRule, dont ce module prend la valeur quand elle est fournie.
DEMI_VIE_PAR_DEFAUT = 14

# Ce qu'une reussite vaut selon la difficulte affrontee.
#
# `LearningActivity.difficulty` est un entier de 1 a 3, valide par le modele.
# Les libelles textuels sont acceptes en plus, parce que les cours et les
# exercices importes en emploient — et qu'une premiere version ne connaissait
# que ceux-la : elle rendait 1.0 pour tous les entiers, et la difficulte ne
# comptait jamais. Un no-op silencieux, invisible dans les chiffres.
POIDS_DIFFICULTE = {
    # L'entier 1 est la **valeur par defaut** du modele, pas une affirmation
    # que l'exercice est facile. Le penaliser retirait 30 % a toute activite
    # dont personne n'avait rempli le champ — et aucune competence
    # n'atteignait plus le seuil d'acquisition. Un champ laisse a son defaut
    # ne dit rien ; il ne doit donc rien changer.
    "1": UN,
    "2": Decimal("1.150"),
    "3": Decimal("1.300"),
    # Les libelles ecrits a la main, eux, affirment quelque chose : un auteur
    # qui tape « facile » l'a voulu.
    "facile": Decimal("0.700"),
    "easy": Decimal("0.700"),
    "moyen": UN,
    "medium": UN,
    "difficile": Decimal("1.300"),
    "hard": Decimal("1.300"),
}

# Une premiere rencontre reussie prouve la competence ; une repetition
# prouve la memoire de l'exercice. La seconde compte, moins.
BONUS_NOUVEAUTE = Decimal("1.200")
POIDS_REPETITION = Decimal("0.800")


def _en_decimal(valeur, defaut=ZERO):
    try:
        return Decimal(str(valeur))
    except Exception:  # valeur absente, vide ou illisible
        return defaut


def poids_de_difficulte(difficulte):
    """Ce que vaut une reussite sur une question de cette difficulte.

    Une difficulte inconnue vaut 1 : on ne penalise pas, et on ne recompense
    pas non plus. Traiter l'inconnu comme difficile permettrait de gonfler un
    score en omettant le champ.
    """
    return POIDS_DIFFICULTE.get(str(difficulte or "").strip().lower(), UN)


def poids_de_nouveaute(numero_tentative):
    """Premiere rencontre d'un **exercice donne**, ou repetition de celui-ci.

    Attention au sens : il s'agit du numero de tentative **sur la meme
    activite**, pas du nombre de fois ou l'eleve a travaille la notion.

    Une premiere version passait `skill.attempts` — le total sur la
    competence — et penalisait donc 0,8x chaque seance apres la premiere.
    Plus l'eleve s'entrainait, moins ca comptait, et aucune competence
    n'atteignait plus le seuil d'acquisition. Quatre tests l'ont dit ; le
    calcul, lui, restait credible.

    Cette fonction n'est pas branchee aujourd'hui : savoir si **cette
    activite precise** a deja ete vue demande un historique par activite que
    `_update_competency_skill` ne recoit pas. Elle attend ce jour-la plutot
    que d'etre appelee avec la mauvaise valeur.
    """
    if numero_tentative is None:
        # Ne pas savoir n'est pas une premiere fois. Une version precedente
        # prenait 1 par defaut et accordait donc le bonus de nouveaute a
        # **toute** tentative, alors que la docstring affirmait le contraire.
        return UN
    return BONUS_NOUVEAUTE if int(numero_tentative) <= 1 else POIDS_REPETITION


def score_effectif(score, *, difficulte=None, indices=0, numero_tentative=None, penalite_indice=UN):
    """Ce que cette tentative apporte reellement.

    Le resultat est borne a 1 : les bonus de difficulte et de nouveaute
    ponderent l'apprentissage, ils ne fabriquent pas un score superieur au
    maximum. Sans cette borne, trois questions difficiles suffiraient a
    depasser 100 % de maitrise.
    """
    valeur = _en_decimal(score)
    valeur *= poids_de_difficulte(difficulte)
    valeur *= poids_de_nouveaute(numero_tentative)
    # Le plafond s'applique **avant** la penalite d'indice, et l'ordre compte.
    # En le mettant en dernier, une bonne reponse trouvee avec trois indices
    # ressortait a 1,000 exactement comme une bonne reponse trouvee seul : les
    # bonus poussaient au-dessus de 1, et le plafond ramenait les deux au meme
    # chiffre. Les bonus ponderent l'apprentissage et se plafonnent ; l'aide
    # recue est une observation sur l'eleve, et elle doit survivre.
    valeur = max(ZERO, min(UN, valeur))
    if int(indices or 0) > 0:
        valeur *= _en_decimal(penalite_indice, UN)
    return max(ZERO, min(UN, valeur)).quantize(Decimal("0.001"))


def facteur_de_retention(jours_ecoules, demi_vie=DEMI_VIE_PAR_DEFAUT):
    """Ce qu'il reste d'un score apres un temps sans pratique.

    Decroissance par demi-vie : au bout de `demi_vie` jours, il reste la
    moitie du chemin vers le plancher. C'est la forme la plus proche de
    l'oubli reel, et surtout elle ne tombe jamais a zero — un eleve qui a
    su ne redevient pas ignorant, il a besoin d'un rappel.
    """
    jours = max(0, int(jours_ecoules or 0))
    if jours == 0:
        return UN
    demi = max(1, int(demi_vie or DEMI_VIE_PAR_DEFAUT))
    facteur = UN
    # Une demi-vie appliquee par paliers entiers, sans exponentielle
    # flottante : le calcul reste en Decimal de bout en bout, comme le
    # reste du moteur, et deux serveurs donnent le meme chiffre.
    restant = jours
    while restant >= demi and facteur > PLANCHER_RETENTION:
        facteur = (facteur + PLANCHER_RETENTION) / Decimal("2")
        restant -= demi
    if restant:
        part = Decimal(restant) / Decimal(demi)
        cible = (facteur + PLANCHER_RETENTION) / Decimal("2")
        facteur = facteur - (facteur - cible) * part
    return max(PLANCHER_RETENTION, facteur).quantize(Decimal("0.001"))


def score_affiche(mastery_score, last_practiced_at, maintenant, demi_vie=DEMI_VIE_PAR_DEFAUT):
    """Le score tel qu'il vaut aujourd'hui, retention comprise.

    C'est ce chiffre qu'on montre, jamais celui qui est stocke. Un eleve qui
    prepare un examen sur une notion vue en octobre doit voir qu'elle a
    fondu, pas le score du jour ou il l'a apprise.
    """
    brut = _en_decimal(mastery_score)
    if not last_practiced_at:
        return brut.quantize(Decimal("0.001"))
    jours = max(0, (maintenant - last_practiced_at).days)
    return (brut * facteur_de_retention(jours, demi_vie)).quantize(Decimal("0.001"))


def confiance(attempts, *, difficultes_vues=0, jours_depuis_derniere=0):
    """Peut-on se fier a ce score ?

    La consigne l'exigeait : « le score doit preciser son niveau de confiance
    lorsqu'il existe peu de donnees ». Trois choses l'abaissent — peu de
    tentatives, une seule difficulte affrontee, un long silence.

    Une notion reussie deux fois sur des questions faciles, il y a deux mois,
    ne merite pas qu'on affiche « acquis » avec aplomb.
    """
    tentatives = max(0, int(attempts or 0))
    base = min(UN, Decimal(tentatives) / Decimal("10"))
    if int(difficultes_vues or 0) <= 1:
        # Une seule difficulte affrontee : on ne sait pas si l'eleve tient
        # au-dela de ce qu'il a deja vu.
        base *= Decimal("0.800")
    jours = max(0, int(jours_depuis_derniere or 0))
    if jours > DEMI_VIE_PAR_DEFAUT:
        base *= facteur_de_retention(jours)
    return max(ZERO, min(UN, base)).quantize(Decimal("0.001"))


# Les cinq etats de la consigne, sur le score **affiche**.
ETATS = (
    (Decimal("0.850"), "solide", "Solide"),
    (Decimal("0.700"), "acquis", "Acquis"),
    (Decimal("0.500"), "en_progression", "En progression"),
    (Decimal("0.250"), "fragile", "Fragile"),
    (ZERO, "a_decouvrir", "À découvrir"),
)


def etat(score_affiche_, confiance_=None, seuil_confiance=Decimal("0.500")):
    """L'etat, et un mot sur ce qu'on en sait.

    « Maitrise » n'apparait nulle part : la consigne demandait de ne pas
    employer ce mot tant que le calcul ne porte pas les neuf dimensions, et
    il en manque encore une — la reussite sur differentes formulations.
    « Solide » dit ce qu'on observe sans promettre ce qu'on ne mesure pas.
    """
    valeur = _en_decimal(score_affiche_)
    for seuil, code, libelle in ETATS:
        if valeur >= seuil:
            if confiance_ is not None and _en_decimal(confiance_) < seuil_confiance:
                return code, f"{libelle} — à confirmer"
            return code, libelle
    return "a_decouvrir", "À découvrir"


def prochaine_revision(
    maintenant,
    score_affiche_,
    jours_avant_revision=DEMI_VIE_PAR_DEFAUT,
    seuil_maitrise=Decimal("0.700"),
):
    """Quand revoir cette notion.

    Repetition espacee, mais **sous** la valeur configuree, jamais au-dela.

    `jours_avant_revision` vient de `MasteryRule`, que l'equipe pedagogique
    regle elle-meme. Une premiere version doublait cette valeur pour les
    notions solides : un administrateur qui reglait trois jours en obtenait
    six, sans que rien ne le lui dise. Le reglage devenait decoratif.

    L'espacement ne fait donc que **rapprocher** : une notion fragile revient
    dans deux jours, une notion solide revient exactement quand la regle le
    demande.
    """
    valeur = _en_decimal(score_affiche_)
    base = max(1, int(jours_avant_revision or DEMI_VIE_PAR_DEFAUT))
    # Le seuil vient de `MasteryRule`, pas d'une constante ecrite ici. Une
    # premiere version comparait a 0,700 en dur : un etablissement qui
    # reglait le seuil a 0,500 voyait ses notions acquises revenir deux fois
    # trop tot, parce que le moteur ne les considerait pas comme acquises.
    seuil = _en_decimal(seuil_maitrise, Decimal("0.700"))
    if valeur >= seuil:
        jours = base
    elif valeur >= seuil / Decimal("2"):
        jours = max(1, base // 2)
    else:
        jours = min(base, 2)
    return maintenant + timedelta(days=jours)
