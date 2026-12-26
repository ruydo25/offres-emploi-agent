"""Lit les alertes d'emploi dans Gmail (lecture seule) et les écrit dans offres/.

Variables d'environnement (secrets GitHub) :
    GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN

Limite v1 : seul l'aperçu du mail (titre, entreprise, extrait) est lu.
Le lieu n'est pas toujours présent ; l'agent compare alors l'extrait à la zone.
"""
import base64
import json
import os
import re
from datetime import date
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

RACINE = Path(__file__).resolve().parent.parent
EXPEDITEURS = [
    "donotreply@jobalert.indeed.com",
    "donotreply@match.indeed.com",
    "contact@jobijoba.com",
    "notify-noreply@google.com",
]
REQUETE = "newer_than:8d (" + " OR ".join(f"from:{e}" for e in EXPEDITEURS) + ")"
MOTIF_TITRE = re.compile(r"^(?P<titre>.+?) chez (?P<entreprise>.+?)(?: et \d+ .*)?$")


def service_gmail():
    identifiants = Credentials(
        token=None,
        refresh_token=os.environ["GMAIL_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["GMAIL_CLIENT_ID"],
        client_secret=os.environ["GMAIL_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
    )
    return build("gmail", "v1", credentials=identifiants, cache_discovery=False)


def entete(message: dict, nom: str) -> str:
    for h in message["payload"]["headers"]:
        if h["name"].lower() == nom.lower():
            return h["value"]
    return ""


def vers_offre(message: dict) -> dict:
    sujet = entete(message, "Subject")
    correspondance = MOTIF_TITRE.match(sujet)
    titre = correspondance["titre"] if correspondance else sujet
    entreprise = correspondance["entreprise"] if correspondance else ""
    return {
        "id": message["id"],
        "titre": titre.strip(),
        "entreprise": entreprise.strip(),
        "lieu": "",
        "description": message.get("snippet", ""),
        "contrat": "",
        "teletravail": False,
        "url": f"https://mail.google.com/mail/u/0/#inbox/{message['threadId']}",
    }


def main() -> int:
    gmail = service_gmail()
    reponse = gmail.users().messages().list(userId="me", q=REQUETE, maxResults=100).execute()
    ids = [m["id"] for m in reponse.get("messages", [])]
    offres = []
    for mid in ids:
        message = gmail.users().messages().get(
            userId="me", id=mid, format="metadata", metadataHeaders=["Subject"]
        ).execute()
        offres.append(vers_offre(message))
    dossier = RACINE / "offres"
    dossier.mkdir(exist_ok=True)
    fichier = dossier / f"gmail-{date.today():%Y%m%d}.json"
    fichier.write_text(json.dumps(offres, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(offres)} alerte(s) écrite(s) dans {fichier.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
