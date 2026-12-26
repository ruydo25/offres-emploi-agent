"""Génère le jeton de rafraîchissement Gmail (à lancer UNE fois, sur ton ordinateur).

Usage :
    pip install -r requirements.txt
    python src/gmail_auth.py chemin/vers/client_secret_xxx.json

Une page Google s'ouvre : connecte-toi avec ruydo25@gmail.com et accepte
l'accès en LECTURE SEULE. Le script affiche ensuite la valeur à copier dans
le secret GitHub GMAIL_REFRESH_TOKEN. Ne la partage dans aucune conversation.
"""
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
    # prompt=consent force Google à renvoyer un jeton de rafraîchissement.
    identifiants = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    if not identifiants.refresh_token:
        print("Aucun jeton de rafraîchissement reçu : relance le script.")
        return 1
    print("\nValeur à copier dans le secret GMAIL_REFRESH_TOKEN :\n")
    print(identifiants.refresh_token)
    return 0


if __name__ == "__main__":
    sys.exit(main())
