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


def test_prompt_contient_offre_et_profil():
    import analyse_ia

    o = offre(titre="Opérateur qualité", entreprise="Exemple", description="contrôle qualité")
    prompt = analyse_ia.construire_prompt(o, "PROFIL-TEST", CRITERES)
    assert "Opérateur qualité" in prompt and "PROFIL-TEST" in prompt and "JSON" in prompt


def test_sans_cle_api_rien_n_est_fait(monkeypatch):
    import analyse_ia

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    o = offre(titre="Test")
    o["analyse"] = {"score": 1}
    analyse_ia.enrichir([o], CRITERES)
    assert "avis_ia" not in o


def test_recap_affiche_section_a_verifier():
    o = offre(titre="Référent handicap", entreprise="Asso", lieu="Aspach-Michelbach")
    recap = agent.construire_recap([], [o])
    assert "À vérifier" in recap and "Référent handicap" in recap


def test_tronquer_respecte_la_limite_et_ajoute_le_lien():
    long = "é" * 5000
    resultat = agent.tronquer(long)
    assert len(resultat.encode("utf-8")) <= agent.LIMITE_NTFY + 200
    assert "récap complet" in resultat


def test_tronquer_laisse_les_petits_textes():
    assert agent.tronquer("court") == "court"


def test_doublons_meme_titre_et_entreprise_ignores(tmp_path, monkeypatch):
    import json as _json

    doublons = [
        {"id": "a", "titre": "Référent handicap", "entreprise": "Asso", "lieu": "Thann", "description": ""},
        {"id": "b", "titre": "Référent handicap", "entreprise": "Asso", "lieu": "Thann", "description": ""},
    ]
    monkeypatch.setattr(agent, "charger_offres", lambda: [dict(o) for o in doublons])
    monkeypatch.setattr(agent, "VUES", tmp_path / "vues.json")
    monkeypatch.setattr(agent, "RECAP", tmp_path / "recap.md")
    monkeypatch.delenv("NTFY_TOPIC", raising=False)
    agent.main()
    recap = (tmp_path / "recap.md").read_text(encoding="utf-8")
    assert recap.count("Référent handicap") == 1
    assert set(_json.loads((tmp_path / "vues.json").read_text(encoding="utf-8"))) == {"a", "b"}


def test_analyser_ignore_les_blocs_de_reflexion():
    import analyse_ia

    class Bloc:
        def __init__(self, type_, texte=""):
            self.type, self.text = type_, texte

    class Reponse:
        content = [Bloc("thinking"), Bloc("text", '{"recommandation": "postuler", "justification": "ok"}')]

    class Messages:
        def create(self, **kw):
            return Reponse()

    class Client:
        messages = Messages()

    avis = analyse_ia.analyser({"titre": "T"}, Client(), "profil", CRITERES)
    assert avis["recommandation"] == "postuler"


def test_analyser_retire_les_balises_json():
    import analyse_ia

    class Bloc:
        type = "text"
        text = '```json\n{"recommandation": "ignorer", "justification": "non"}\n```'

    class Reponse:
        content = [Bloc()]

    class Messages:
        def create(self, **kw):
            return Reponse()

    class Client:
        messages = Messages()

    avis = analyse_ia.analyser({"titre": "T"}, Client(), "profil", CRITERES)
    assert avis == {"recommandation": "ignorer", "justification": "non"}
