"""Agent d'analyse d'offres d'emploi : filtre, score et récap quotidien.

Entrée : fichiers JSON dans offres/ (une liste d'offres par fichier) :
  {"id": "...", "titre": "...", "entreprise": "...", "lieu": "...",
   "description": "...", "contrat": "CDI", "teletravail": false, "url": "..."}
Sortie : recap.md, et notification ntfy si NTFY_TOPIC est défini.
"""
import json
import os
import sys
import unicodedata
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CRITERES = RACINE / "config" / "criteres.json"
VUES = RACINE / "offres" / "vues.json"
RECAP = RACINE / "recap.md"


def normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte or "")
    return "".join(c for c in texte if not unicodedata.combining(c)).lower()


def dans_la_zone(offre: dict, criteres: dict) -> bool:
    """Vrai si l'offre est dans une commune de la zone, ou en télétravail si accepté."""
    zone = criteres["zone"]
    if zone.get("teletravail_hors_zone_accepte") and offre.get("teletravail"):
        return True
    # Si le lieu est absent (alertes email), on cherche une commune dans l'extrait.
    lieu = normaliser(offre.get("lieu") or offre.get("description", ""))
    return any(normaliser(c) in lieu for c in zone["communes_indicatives"])


def exclue(offre: dict, criteres: dict) -> bool:
    texte = normaliser(f"{offre.get('titre', '')} {offre.get('description', '')}")
    if criteres["exclusions"].get("interim_sans_perspective") and "interim" in texte:
        return True
    return False


def scorer(offre: dict, criteres: dict) -> dict:
    """Score par famille : mots-clés positifs (1 point) et bonus (0,5 point)."""
    texte = normaliser(f"{offre.get('titre', '')} {offre.get('description', '')}")
    resultats = {}
    for nom, famille in criteres["familles"].items():
        points = sum(1 for m in famille["mots_cles_positifs"] if normaliser(m) in texte)
        points += 0.5 * sum(1 for m in famille["bonus"] if normaliser(m) in texte)
        resultats[nom] = points
    meilleure = max(resultats, key=resultats.get)
    return {"scores": resultats, "famille": meilleure, "score": resultats[meilleure]}


def charger_offres() -> list[dict]:
    offres = []
    for fichier in sorted((RACINE / "offres").glob("*.json")):
        if fichier.name == "vues.json":
            continue
        offres.extend(json.loads(fichier.read_text(encoding="utf-8")))
    return offres


def charger_vues() -> set[str]:
    return set(json.loads(VUES.read_text(encoding="utf-8"))) if VUES.exists() else set()


def construire_recap(offres_retenues: list[dict], a_verifier: list[dict] | None = None) -> str:
    lignes = ["# Récap des offres", ""]
    if not offres_retenues:
        lignes.append("Aucune nouvelle offre correspondante aujourd'hui.")
    for o in sorted(offres_retenues, key=lambda x: x["analyse"]["score"], reverse=True):
        a = o["analyse"]
        lignes.append(
            f"- **{o['titre']}** — {o.get('entreprise', '?')} ({o.get('lieu', '?')}) — "
            f"famille : {a['famille']}, score {a['score']:g}"
        )
        if o.get("url"):
            lignes.append(f"  {o['url']}")
        if o.get("avis_ia"):
            avis = o["avis_ia"]
            lignes.append(f"  Avis IA : {avis.get('recommandation', '?')} — {avis.get('justification', '')}")
    if a_verifier:
        lignes += ["", "## À vérifier (dans la zone, sans mot-clé)", ""]
        for o in a_verifier:
            lignes.append(f"- **{o['titre']}** — {o.get('entreprise', '?')} ({o.get('lieu') or 'lieu dans l\'extrait'})")
            if o.get("url"):
                lignes.append(f"  {o['url']}")
    return "\n".join(lignes) + "\n"


LIMITE_NTFY = 3500  # octets, pour rester sous la limite d'une notification ntfy
LIEN_RECAP = "https://github.com/ruydo25/offres-emploi-agent/blob/main/recap.md"


def tronquer(texte: str, limite: int = LIMITE_NTFY) -> str:
    """Coupe le texte à la limite d'octets sans casser un caractère UTF-8."""
    octets = texte.encode("utf-8")
    if len(octets) <= limite:
        return texte
    coupe = octets[: limite - 80].decode("utf-8", errors="ignore")
    return coupe + f"\n\n… récap complet : {LIEN_RECAP}"


def envoyer_ntfy(titre: str, corps: str) -> None:
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return
    requete = urllib.request.Request(
        f"https://ntfy.sh/{topic}",
        data=tronquer(corps).encode("utf-8"),
        headers={"Title": titre, "Click": LIEN_RECAP},
    )
    urllib.request.urlopen(requete, timeout=10)


def main() -> int:
    criteres = json.loads(CRITERES.read_text(encoding="utf-8"))
    vues = charger_vues()
    retenues = []
    a_verifier = []
    deja_vues_cette_fois = set()
    for offre in charger_offres():
        if offre["id"] in vues:
            continue
        vues.add(offre["id"])
        # Même offre reçue dans plusieurs alertes : on ne la traite qu'une fois.
        cle = (normaliser(offre.get("titre", "")), normaliser(offre.get("entreprise", "")))
        if cle in deja_vues_cette_fois:
            continue
        deja_vues_cette_fois.add(cle)
        if not dans_la_zone(offre, criteres) or exclue(offre, criteres):
            continue
        offre["analyse"] = scorer(offre, criteres)
        if offre["analyse"]["score"] > 0:
            retenues.append(offre)
        else:
            a_verifier.append(offre)

    if retenues:
        from analyse_ia import enrichir  # import local : le module est optionnel

        enrichir(retenues, criteres)

    VUES.write_text(json.dumps(sorted(vues), ensure_ascii=False, indent=2), encoding="utf-8")
    recap = construire_recap(retenues, a_verifier)
    RECAP.write_text(recap, encoding="utf-8")
    envoyer_ntfy(
        f"Offres : {len(retenues)} retenue(s), {len(a_verifier)} à vérifier",
        recap,
    )
    print(recap)
    return 0


if __name__ == "__main__":
    sys.exit(main())
