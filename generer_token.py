"""
AUTO-AFRIT — Script de génération du token OAuth2 Google
=========================================================
À exécuter UNE SEULE FOIS pour obtenir le refresh_token.
Ce token permet à l'app d'accéder à Gmail et Google Sheets
sans re-demander l'autorisation à chaque démarrage.

Usage : py generer_token.py

BTS SIO SLAM — Orléans, France — 2026
"""

import json
import os
from pathlib import Path

# Imports OAuth2 Google
try:
    from google_auth_oauthlib.flow import InstalledAppFlow
except ImportError:
    print("❌ Installez d'abord : pip install google-auth-oauthlib")
    exit(1)

# Scopes nécessaires pour Gmail (brouillons) + Sheets (lecture/écriture)
SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose",    # Créer des brouillons Gmail
    "https://www.googleapis.com/auth/spreadsheets",     # Lire/écrire Google Sheets
]

FICHIER_CREDENTIALS = Path("credentials.json")
FICHIER_SECRETS     = Path(".streamlit/secrets.toml")


def main():
    print("=" * 60)
    print("  AUTO-AFRIT — Génération du token OAuth2 Google")
    print("=" * 60)

    # Vérification du fichier credentials.json
    if not FICHIER_CREDENTIALS.exists():
        print()
        print("❌ FICHIER INTROUVABLE : credentials.json")
        print()
        print("📋 PROCÉDURE :")
        print("  1. Allez sur : https://console.cloud.google.com")
        print("  2. APIs et services → Identifiants → + Créer des identifiants")
        print("  3. ID client OAuth → Application de bureau → Télécharger le JSON")
        print("  4. Renommez le fichier en 'credentials.json'")
        print("  5. Placez-le dans le dossier auto-afrit/")
        print("  6. Relancez ce script")
        return

    print()
    print("✅ credentials.json trouvé")
    print()
    print("🌐 Ouverture du navigateur pour l'autorisation Google...")
    print("   → Connectez-vous avec le compte Gmail à utiliser")
    print("   → Autorisez l'accès à Gmail et Google Sheets")
    print()

    # Lancement du flux OAuth2 (ouvre le navigateur)
    flow = InstalledAppFlow.from_client_secrets_file(
        str(FICHIER_CREDENTIALS),
        scopes=SCOPES,
    )

    # port=0 = port aléatoire disponible (évite les conflits)
    credentials = flow.run_local_server(port=0)

    # Extraction des informations du token
    token_info = {
        "type":          "authorized_user",
        "client_id":     credentials.client_id,
        "client_secret": credentials.client_secret,
        "refresh_token": credentials.refresh_token,
    }

    print()
    print("✅ Autorisation accordée !")
    print()
    print("=" * 60)
    print("  COPIEZ CES VALEURS dans .streamlit/secrets.toml")
    print("  Section [google_oauth]")
    print("=" * 60)
    print()
    print(f"  type           = \"{token_info['type']}\"")
    print(f"  client_id      = \"{token_info['client_id']}\"")
    print(f"  client_secret  = \"{token_info['client_secret']}\"")
    print(f"  refresh_token  = \"{token_info['refresh_token']}\"")
    print()

    # Mise à jour automatique de secrets.toml si possible
    if FICHIER_SECRETS.exists():
        contenu = FICHIER_SECRETS.read_text(encoding="utf-8")

        # Remplacement des placeholders dans [google_oauth]
        contenu = contenu.replace(
            'client_id                   = "VOTRE_CLIENT_ID_GOOGLE"',
            f'client_id                   = "{token_info["client_id"]}"'
        )
        contenu = contenu.replace(
            'client_secret               = "VOTRE_CLIENT_SECRET_GOOGLE"',
            f'client_secret               = "{token_info["client_secret"]}"'
        )
        contenu = contenu.replace(
            'refresh_token               = "VOTRE_REFRESH_TOKEN_GOOGLE"',
            f'refresh_token               = "{token_info["refresh_token"]}"'
        )

        FICHIER_SECRETS.write_text(contenu, encoding="utf-8")
        print("✅ secrets.toml mis à jour automatiquement !")
        print(f"   → {FICHIER_SECRETS.absolute()}")
    else:
        print("⚠️  secrets.toml introuvable — copiez les valeurs manuellement ci-dessus.")

    print()
    print("🚀 Configuration terminée ! Redémarrez Streamlit pour activer Google Sync.")
    print()

    # Sauvegarde du token brut (optionnel — pour debug)
    Path("token_backup.json").write_text(
        json.dumps(token_info, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print("💾 Sauvegarde : token_backup.json (ne committez PAS ce fichier)")


if __name__ == "__main__":
    main()
