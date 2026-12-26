import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

import agent  # noqa: E402

CRITERES = json.loads((RACINE / "config" / "criteres.json").read_text(encoding="utf-8"))


def offre(**kw):
    base = {"id": "1", "titre": "", "entreprise": "", "lieu": "", "description": "", "teletravail": False}
    base.update(kw)
    return base


def test_zone_commune_proche():
    assert agent.dans_la_zone(offre(lieu="Mulhouse (68)"), CRITERES)


def test_zone_hors_rayon_refusee():
    assert not agent.dans_la_zone(offre(lieu="Colmar (68)"), CRITERES)


def test_teletravail_accepte_hors_zone():
    assert agent.dans_la_zone(offre(lieu="Paris", teletravail=True), CRITERES)


def test_scoring_famille_production():
    o = offre(titre="Opérateur production et qualité", description="polyvalence, amélioration continue")
    resultat = agent.scorer(o, CRITERES)
    assert resultat["famille"] == "production_qualite_numerique"
    assert resultat["score"] >= 3


def test_interim_exclu():
    assert agent.exclue(offre(titre="Intérim opérateur"), CRITERES)
