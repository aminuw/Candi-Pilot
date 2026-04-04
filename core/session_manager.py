"""
AUTO-AFRIT — Gestionnaire d'état de session Streamlit
======================================================
Ce module encapsule tous les accès à st.session_state dans une classe typée.
Cela évite les accès directs aux clés de session dispersés dans app.py
et garantit la cohérence de l'état de l'application.

BTS SIO SLAM — Orléans, France — 2026
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

import streamlit as st


# ------------------------------------------------------------------------------
# Schéma typé d'une offre d'emploi
# ------------------------------------------------------------------------------
@dataclass
class OffreEmploi:
    """Représente une offre d'emploi scrapée et enrichie par l'IA."""
    titre: str = ""
    entreprise: str = ""
    localisation: str = ""
    description: str = ""
    url: str = ""
    source: str = ""          # LinkedIn, Indeed, France Travail...
    score: Optional[int] = None          # Score de compatibilité IA (0-100)
    gaps: list[str] = field(default_factory=list)  # Compétences manquantes
    statut: str = "nouveau"   # nouveau / analysé / candidaté / archivé


# ------------------------------------------------------------------------------
# Schéma typé des données extraites du CV
# ------------------------------------------------------------------------------
@dataclass
class DonneesCV:
    """Faits bruts extraits du CV — source de vérité immuable pour l'IA."""
    competences: list[str] = field(default_factory=list)
    experiences: list[dict[str, str]] = field(default_factory=list)
    formations: list[dict[str, str]] = field(default_factory=list)
    langues: list[str] = field(default_factory=list)
    resume_brut: str = ""         # Texte brut du PDF pour le cache de hash
    fichier_bytes: bytes = b""    # Bytes du PDF original — utilisé pour PJ Gmail
    nom_fichier: str = "CV.pdf"   # Nom du fichier PDF uploadé


# ------------------------------------------------------------------------------
# Gestionnaire centralisé de l'état de session
# ------------------------------------------------------------------------------
class SessionManager:
    """
    Couche d'abstraction sur st.session_state.
    Toutes les lectures/écritures de session passent par cette classe.
    """

    # Clés de session — toutes centralisées ici pour éviter les typos
    _CLE_OFFRES        = "offres"
    _CLE_OFFRE_ACTIVE  = "offre_active"
    _CLE_CV_DONNEES    = "cv_donnees"
    _CLE_CV_PDF_BYTES  = "cv_pdf_bytes"
    _CLE_LETTRES_GEN   = "lettres_generees"
    _CLE_CV_ADAPTE     = "cv_adapte"
    _CLE_GOOGLE_AUTH   = "google_auth_ok"
    _CLE_ONGLET_ACTIF  = "onglet_actif"

    @classmethod
    def initialiser(cls) -> None:
        """
        Initialise toutes les clés de session avec leurs valeurs par défaut.
        Doit être appelée UNE SEULE FOIS au démarrage de app.py.
        """
        valeurs_defaut: dict[str, Any] = {
            cls._CLE_OFFRES:        [],
            cls._CLE_OFFRE_ACTIVE:  None,
            cls._CLE_CV_DONNEES:    None,
            cls._CLE_CV_PDF_BYTES:  None,
            cls._CLE_LETTRES_GEN:   {},
            cls._CLE_CV_ADAPTE:     {},
            cls._CLE_GOOGLE_AUTH:   False,
            cls._CLE_ONGLET_ACTIF:  "scan",
        }
        for cle, valeur in valeurs_defaut.items():
            if cle not in st.session_state:
                st.session_state[cle] = valeur

    # --- Offres d'emploi -------------------------------------------------------

    @classmethod
    def get_offres(cls) -> list[OffreEmploi]:
        """Retourne la liste des offres scrapées."""
        return st.session_state.get(cls._CLE_OFFRES, [])

    @classmethod
    def set_offres(cls, offres: list[OffreEmploi]) -> None:
        """Remplace la liste des offres (résultat d'un nouveau scan)."""
        st.session_state[cls._CLE_OFFRES] = offres

    @classmethod
    def ajouter_offre(cls, offre: OffreEmploi) -> None:
        """Ajoute une offre à la liste existante."""
        st.session_state[cls._CLE_OFFRES].append(offre)

    @classmethod
    def get_offre_active(cls) -> Optional[OffreEmploi]:
        """Retourne l'offre sélectionnée pour analyse."""
        return st.session_state.get(cls._CLE_OFFRE_ACTIVE)

    @classmethod
    def set_offre_active(cls, offre: OffreEmploi) -> None:
        """Définit l'offre en cours d'analyse."""
        st.session_state[cls._CLE_OFFRE_ACTIVE] = offre

    # --- CV -------------------------------------------------------------------

    @classmethod
    def get_cv_donnees(cls) -> Optional[DonneesCV]:
        """Retourne les données structurées extraites du CV."""
        return st.session_state.get(cls._CLE_CV_DONNEES)

    @classmethod
    def set_cv_donnees(cls, donnees: DonneesCV) -> None:
        """Enregistre les faits extraits du CV (source de vérité IA)."""
        st.session_state[cls._CLE_CV_DONNEES] = donnees

    @classmethod
    def get_cv_pdf_bytes(cls) -> Optional[bytes]:
        """Retourne les octets bruts du PDF uploadé."""
        return st.session_state.get(cls._CLE_CV_PDF_BYTES)

    @classmethod
    def set_cv_pdf_bytes(cls, pdf_bytes: bytes) -> None:
        """Stocke le PDF brut en mémoire de session."""
        st.session_state[cls._CLE_CV_PDF_BYTES] = pdf_bytes

    # --- Documents générés ----------------------------------------------------

    @classmethod
    def get_lettre(cls, url_offre: str) -> Optional[str]:
        """Retourne la lettre de motivation générée pour une offre donnée."""
        return st.session_state[cls._CLE_LETTRES_GEN].get(url_offre)

    @classmethod
    def set_lettre(cls, url_offre: str, lettre: str) -> None:
        """Enregistre la lettre de motivation générée pour une offre."""
        st.session_state[cls._CLE_LETTRES_GEN][url_offre] = lettre

    @classmethod
    def get_cv_adapte(cls, url_offre: str) -> Optional[str]:
        """Retourne le CV adapté généré pour une offre donnée."""
        return st.session_state[cls._CLE_CV_ADAPTE].get(url_offre)

    @classmethod
    def set_cv_adapte(cls, url_offre: str, cv_texte: str) -> None:
        """Enregistre le CV adapté généré pour une offre."""
        st.session_state[cls._CLE_CV_ADAPTE][url_offre] = cv_texte

    # --- Auth Google ----------------------------------------------------------

    @classmethod
    def is_google_auth(cls) -> bool:
        """Retourne True si l'utilisateur est authentifié Google."""
        return st.session_state.get(cls._CLE_GOOGLE_AUTH, False)

    @classmethod
    def set_google_auth(cls, etat: bool) -> None:
        """Met à jour le statut d'authentification Google."""
        st.session_state[cls._CLE_GOOGLE_AUTH] = etat

    # --- Utilitaires ----------------------------------------------------------

    @classmethod
    def reset_complet(cls) -> None:
        """Réinitialise toute la session (bouton 'Nouveau projet')."""
        for cle in [
            cls._CLE_OFFRES, cls._CLE_OFFRE_ACTIVE, cls._CLE_CV_DONNEES,
            cls._CLE_CV_PDF_BYTES, cls._CLE_LETTRES_GEN, cls._CLE_CV_ADAPTE,
        ]:
            if cle in st.session_state:
                del st.session_state[cle]
        cls.initialiser()
