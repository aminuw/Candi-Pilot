"""
AUTO-AFRIT — GoogleService (Sheets + Gmail OAuth2)
===================================================
Ce module gère l'intégration Google :
  - Authentification OAuth2 (flux pour application desktop)
  - Google Sheets : logging des candidatures
  - Gmail : création de brouillons (drafts) personnalisés

Sécurité :
  - Les credentials OAuth2 sont stockés dans .streamlit/secrets.toml
  - Le token de refresh est utilisé pour éviter la re-connexion à chaque session

BTS SIO SLAM — Orléans, France — 2026
"""

from __future__ import annotations

import base64
import json
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from datetime import datetime
from pathlib import Path
from typing import Optional

import streamlit as st
from loguru import logger

# Bibliothèques Google API
try:
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    GOOGLE_API_DISPONIBLE = True
except ImportError:
    GOOGLE_API_DISPONIBLE = False
    logger.warning("Bibliothèques Google API non disponibles.")


# ==============================================================================
# Constantes Google API
# ==============================================================================

# Périmètres d'autorisation demandés à l'utilisateur
# IMPORTANT : ne pas ajouter d'autres scopes sans régénérer le refresh_token
SCOPES_GOOGLE = [
    "https://www.googleapis.com/auth/spreadsheets",   # Lecture/écriture Sheets
    "https://www.googleapis.com/auth/gmail.compose",  # Création de brouillons uniquement
    # NOTE : gmail.readonly supprimé — incompatible avec gmail.compose (invalid_scope)
]

# Nom de la feuille de suivi dans Google Sheets
NOM_FEUILLE_SUIVI = "Suivi Candidatures"

# En-têtes des colonnes de la feuille de suivi
EN_TETES_SHEET = [
    "Date", "Titre du poste", "Entreprise", "Localisation",
    "Source", "Score IA", "Statut", "URL Offre", "Notes"
]


# ==============================================================================
# Classe principale GoogleService
# ==============================================================================

class GoogleService:
    """
    Service d'intégration Google (Sheets + Gmail).
    Gère le flux OAuth2 et fournit des méthodes haut niveau
    pour enregistrer les candidatures et créer des brouillons Gmail.
    """

    def __init__(self) -> None:
        """Initialise le service Google (sans authentification immédiate)."""
        self._credentials: Optional[Credentials] = None
        self._service_sheets = None
        self._service_gmail  = None
        logger.info("GoogleService initialisé (authentification requise).")

    # --------------------------------------------------------------------------
    # Authentification OAuth2
    # --------------------------------------------------------------------------

    def authentifier(self) -> bool:
        """
        Lance le flux OAuth2 pour autoriser l'application.
        Utilise les credentials stockés dans .streamlit/secrets.toml.

        Returns:
            bool: True si l'authentification réussit, False sinon
        """
        if not GOOGLE_API_DISPONIBLE:
            logger.error("Impossible d'authentifier : bibliothèques Google absentes.")
            return False

        try:
            # Récupération des credentials OAuth2 depuis les secrets Streamlit
            oauth_config = st.secrets.get("google_oauth", {})

            if not oauth_config:
                logger.error("Secrets Google OAuth absents de .streamlit/secrets.toml")
                return False

            # Création des credentials depuis le refresh token
            self._credentials = Credentials(
                token=None,
                refresh_token=oauth_config.get("refresh_token"),
                token_uri="https://oauth2.googleapis.com/token",
                client_id=oauth_config.get("client_id"),
                client_secret=oauth_config.get("client_secret"),
                scopes=SCOPES_GOOGLE,
            )

            # Actualisation du token (vérification de validité)
            if self._credentials.expired or not self._credentials.valid:
                self._credentials.refresh(Request())

            # Construction des services Google API
            self._service_sheets = build("sheets", "v4", credentials=self._credentials)
            self._service_gmail  = build("gmail",  "v1", credentials=self._credentials)

            logger.success("Authentification Google réussie.")
            return True

        except Exception as e:
            logger.error(f"Erreur authentification Google : {e}")
            return False

    def est_authentifie(self) -> bool:
        """Vérifie si les credentials sont valides et non expirés."""
        return (
            self._credentials is not None
            and self._credentials.valid
            and not self._credentials.expired
        )

    # --------------------------------------------------------------------------
    # Google Sheets — Logging des candidatures
    # --------------------------------------------------------------------------

    def initialiser_feuille(self, spreadsheet_id: str) -> bool:
        """
        Initialise la feuille de suivi dans le Google Sheets.
        Crée automatiquement l'onglet "Suivi Candidatures" s'il n'existe pas,
        puis insère les en-têtes si la feuille est vide.

        Args:
            spreadsheet_id: ID du Google Sheets (depuis l'URL)

        Returns:
            bool: True si l'initialisation réussit
        """
        if not self.est_authentifie() or not self._service_sheets:
            logger.error("Non authentifié — impossible d'initialiser la feuille.")
            return False

        try:
            # Étape 1 : Récupération des onglets existants du classeur
            classeur = (
                self._service_sheets.spreadsheets()
                .get(spreadsheetId=spreadsheet_id)
                .execute()
            )
            onglets_existants = [
                s["properties"]["title"]
                for s in classeur.get("sheets", [])
            ]
            logger.info(f"Onglets trouvés dans le Sheets : {onglets_existants}")

            # Étape 2 : Création de l'onglet si absent
            if NOM_FEUILLE_SUIVI not in onglets_existants:
                logger.info(f"Onglet '{NOM_FEUILLE_SUIVI}' absent — création en cours...")
                self._service_sheets.spreadsheets().batchUpdate(
                    spreadsheetId=spreadsheet_id,
                    body={
                        "requests": [{
                            "addSheet": {
                                "properties": {
                                    "title": NOM_FEUILLE_SUIVI,
                                    "gridProperties": {"rowCount": 1000, "columnCount": 10},
                                }
                            }
                        }]
                    },
                ).execute()
                logger.success(f"Onglet '{NOM_FEUILLE_SUIVI}' créé.")

            # Étape 3 : Ajout des en-têtes si la feuille est vide
            # NOTE : on entoure le nom de l'onglet de guillemets simples
            # car il contient un espace ('Suivi Candidatures')
            range_a1 = f"'{NOM_FEUILLE_SUIVI}'!A1:A1"
            range_headers = f"'{NOM_FEUILLE_SUIVI}'!A1"
            resultat = (
                self._service_sheets.spreadsheets().values()
                .get(
                    spreadsheetId=spreadsheet_id,
                    range=range_a1,
                )
                .execute()
            )

            if not resultat.get("values"):
                self._service_sheets.spreadsheets().values().update(
                    spreadsheetId=spreadsheet_id,
                    range=range_headers,
                    valueInputOption="RAW",
                    body={"values": [EN_TETES_SHEET]},
                ).execute()
                logger.success("En-têtes de la feuille de suivi créés.")

            return True

        except HttpError as e:
            logger.error(f"Erreur Google Sheets (initialisation) : {e}")
            # Message d'aide selon le code d'erreur
            if "404" in str(e):
                logger.error(
                    "Sheets 404 : Vérifiez que l'ID du Sheets est correct "
                    "et que le compte Google a accès au document."
                )
            elif "403" in str(e):
                logger.error(
                    "Sheets 403 : Le compte Google n'a pas les droits d'écriture "
                    "sur ce Sheets. Partagez le document en modification."
                )
            return False


    def enregistrer_candidature(
        self,
        spreadsheet_id: str,
        titre: str,
        entreprise: str,
        localisation: str,
        source: str,
        score: int,
        url_offre: str,
        notes: str = "",
    ) -> bool:
        """
        Enregistre une nouvelle ligne de candidature dans Google Sheets.

        Args:
            spreadsheet_id: ID du Google Sheets
            titre: Intitulé du poste
            entreprise: Nom de l'entreprise
            localisation: Lieu du poste
            source: Plateforme d'origine (LinkedIn, Indeed, etc.)
            score: Score de compatibilité IA (0-100)
            url_offre: URL de l'offre d'emploi
            notes: Notes personnelles du candidat

        Returns:
            bool: True si l'enregistrement réussit
        """
        if not self.est_authentifie() or not self._service_sheets:
            logger.error("Non authentifié — impossible d'enregistrer.")
            return False

        # Initialisation préventive de la feuille
        self.initialiser_feuille(spreadsheet_id)

        # Ligne à insérer
        nouvelle_ligne = [
            datetime.now().strftime("%d/%m/%Y %H:%M"),
            titre,
            entreprise,
            localisation,
            source,
            f"{score}/100",
            "Postulé",
            url_offre,
            notes,
        ]

        try:
            self._service_sheets.spreadsheets().values().append(
                spreadsheetId=spreadsheet_id,
                range=f"'{NOM_FEUILLE_SUIVI}'!A:I",  # Guillemets simples pour espace
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body={"values": [nouvelle_ligne]},
            ).execute()

            logger.success(f"Candidature enregistrée : {titre} @ {entreprise}")
            return True

        except HttpError as e:
            logger.error(f"Erreur Google Sheets (ajout ligne) : {e}")
            return False

    # --------------------------------------------------------------------------
    # Gmail — Création de brouillons (Drafts)
    # --------------------------------------------------------------------------

    def creer_brouillon(
        self,
        destinataire: str,
        sujet: str,
        corps_html: str,
        pieces_jointes: Optional[list[tuple[bytes, str]]] = None,
        # Alias de compatibilité pour l'ancien paramètre pdf_bytes/nom_pdf
        pdf_bytes: Optional[bytes] = None,
        nom_pdf: str = "lettre_motivation.pdf",
    ) -> Optional[str]:
        """
        Crée un brouillon Gmail avec la lettre de motivation.

        Args:
            destinataire:    Adresse email de l'entreprise/recruteur
            sujet:           Objet du mail
            corps_html:      Corps du mail en HTML
            pieces_jointes:  Liste de tuples (bytes_pdf, nom_fichier) — plusieurs PJ possibles
            pdf_bytes:       [compat] PDF unique en bytes (ignoré si pieces_jointes fourni)
            nom_pdf:         [compat] Nom du fichier PDF unique

        Returns:
            str: ID du brouillon créé, ou None si échec
        """
        if not self.est_authentifie() or not self._service_gmail:
            logger.error("Non authentifié — impossible de créer le brouillon.")
            return None

        try:
            # Construction du message MIME multipart
            message = MIMEMultipart("mixed")
            message["To"]      = destinataire
            message["Subject"] = sujet

            # Corps HTML du mail
            corps = MIMEMultipart("alternative")
            corps.attach(MIMEText(corps_html, "html", "utf-8"))
            message.attach(corps)

            # Normalisation des pièces jointes
            # Priorité : pieces_jointes[] > pdf_bytes (compat)
            pjs: list[tuple[bytes, str]] = []
            if pieces_jointes:
                pjs = [(b, n) for b, n in pieces_jointes if b]
            elif pdf_bytes:
                pjs = [(pdf_bytes, nom_pdf)]

            # Ajout de chaque pièce jointe
            for pj_bytes, pj_nom in pjs:
                pj = MIMEApplication(pj_bytes, Name=pj_nom)
                pj["Content-Disposition"] = f'attachment; filename="{pj_nom}"'
                message.attach(pj)
                logger.debug(f"Pièce jointe ajoutée : {pj_nom} ({len(pj_bytes):,} octets)")

            # Encodage Base64 URL-safe pour l'API Gmail
            message_encode = base64.urlsafe_b64encode(
                message.as_bytes()
            ).decode("utf-8")

            # Création du brouillon via l'API Gmail
            brouillon = (
                self._service_gmail.users().drafts()
                .create(userId="me", body={"message": {"raw": message_encode}})
                .execute()
            )

            draft_id = brouillon.get("id", "")
            logger.success(
                f"Brouillon Gmail créé — ID : {draft_id} — {len(pjs)} PJ(s)"
            )
            return draft_id

        except HttpError as e:
            logger.error(f"Erreur Gmail (création brouillon) : {e}")
            return None

    def get_adresse_email(self) -> Optional[str]:
        """
        Récupère l'adresse email de l'utilisateur authentifié.
        Utilisé pour pré-remplir l'expéditeur dans la lettre.

        Returns:
            str: Adresse email ou None si non disponible
        """
        if not self.est_authentifie() or not self._service_gmail:
            return None

        try:
            profil = self._service_gmail.users().getProfile(userId="me").execute()
            return profil.get("emailAddress")
        except Exception as e:
            logger.error(f"Impossible de récupérer l'email : {e}")
            return None
