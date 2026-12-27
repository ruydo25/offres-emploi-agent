"""Analyse détaillée des offres retenues, avec l'API Claude.

Optionnel : sans ANTHROPIC_API_KEY, rien n'est fait et le récap reste inchangé.
Variables d'environnement :
    ANTHROPIC_API_KEY  (secret GitHub)
    ANALYSE_MAX        nombre maximum d'offres analysées par jour (défaut : 15)
"""
import json
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
PROFIL = RACINE / "config" / "profil.md"
MODELE = "claude-haiku-5-5"


def construire_prompt(offre: dict, profil: str, criteres: dict) -> str:
    return (
        "Tu aides une personne à décider si elle doit postuler à une offre d'emploi.\n\n"
        f"Profil :\n{profil}\n\n"
        f"Critères :\n{json.dumps(criteres, ensure_ascii=False)}\n\n"
        f"Offre :\nTitre : {offre.get('titre', '')}\n"
        f"Entreprise : {offre.get('entreprise', '')}\n"
        f"Lieu : {offre.get('lieu', '') or 'non précisé'}\n"
        f"Extrait : {offre.get('description', '')}\n\n"
        "Réponds en français, en JSON strict avec les clés : "
        '"points_forts" (liste), "ecarts" (liste), "recommandation" '
        '("postuler", "a_surveiller" ou "ignorer") et "justification" (2 phrases maximum). '
        "Ne fonde pas l'avis sur des informations absentes de l'extrait."
    )


def analyser(offre: dict, client, profil: str, criteres: dict) -> dict:
    reponse = client.messages.create(
        model=MODELE,
        max_tokens=600,
        messages=[{"role": "user", "content": construire_prompt(offre, profil, criteres)}],
    )
    # Le modèle peut renvoyer d'autres blocs (réflexion) : on garde le bloc de texte.
    texte = "".join(b.text for b in reponse.content if getattr(b, "type", "") == "text").strip()
    # Retire les balises ```json ... ``` éventuelles autour de la réponse.
    if texte.startswith("```"):
        texte = texte.strip("`").removeprefix("json").strip()
    try:
        return json.loads(texte)
    except json.JSONDecodeError:
        return {"justification": texte[:300], "recommandation": "a_surveiller"}


def enrichir(offres: list[dict], criteres: dict) -> None:
    """Ajoute la clé 'avis_ia' aux offres, dans la limite ANALYSE_MAX."""
    cle = os.environ.get("ANTHROPIC_API_KEY")
    if not cle or not offres:
        return
    import anthropic  # importé ici pour que le reste du script fonctionne sans le paquet

    client = anthropic.Anthropic(api_key=cle)
    profil = PROFIL.read_text(encoding="utf-8")
    limite = int(os.environ.get("ANALYSE_MAX", "15"))
    for offre in sorted(offres, key=lambda o: o["analyse"]["score"], reverse=True)[:limite]:
        try:
            offre["avis_ia"] = analyser(offre, client, profil, criteres)
        except Exception as erreur:  # un avis raté ne doit pas bloquer le récap
            print(f"Analyse IA impossible pour {offre.get('titre', '?')} : {erreur}")
