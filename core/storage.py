"""
AUTO-AFRIT — Stockage persistant des offres vues
=================================================
Système de déduplication : évite de revoir les mêmes offres
à chaque nouvelle recherche. Stockage local en JSON.

Fonctionnement :
  - Chaque offre vue est enregistrée par son URL (empreinte unique)
  - À chaque recherche, les offres déjà vues sont filtrées
  - L'utilisateur peut réinitialiser l'historique depuis l'UI

BTS SIO SLAM — Orléans, France — 2026
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from loguru import logger

# Dossier de données local (créé automatiquement)
DOSSIER_DATA   = Path(__file__).parent.parent / "data"
FICHIER_VUS    = DOSSIER_DATA / "offres_vues.json"


# ==============================================================================
# Fonctions de lecture / écriture
# ==============================================================================

def charger_historique() -> dict:
    """
    Charge l'historique complet des offres vues.

    Returns:
        dict : {
            "urls":  list[str],   # URLs des offres vues
            "count": int,         # Nombre total
            "mis_a_jour": str     # Date de dernière mise à jour
        }
    """
    if not FICHIER_VUS.exists():
        return {"urls": [], "count": 0, "mis_a_jour": ""}
    try:
        with open(FICHIER_VUS, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning(f"Historique corrompu — réinitialisation : {e}")
        return {"urls": [], "count": 0, "mis_a_jour": ""}


def _sauvegarder_historique(urls: set[str]) -> None:
    """Sauvegarde l'ensemble des URLs vues dans le fichier JSON."""
    DOSSIER_DATA.mkdir(parents=True, exist_ok=True)
    data = {
        "urls":       sorted(urls),
        "count":      len(urls),
        "mis_a_jour": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    with open(FICHIER_VUS, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def charger_urls_vues() -> set[str]:
    """Retourne un set rapide des URLs déjà vues."""
    return set(charger_historique().get("urls", []))


# ==============================================================================
# Opérations principales
# ==============================================================================

def filtrer_nouvelles_offres(offres: list[dict]) -> tuple[list[dict], int]:
    """
    Filtre les offres déjà vues et retourne uniquement les nouvelles.

    Args:
        offres: Liste complète des offres retournées par le scraper

    Returns:
        tuple : (offres_nouvelles, nb_offres_masquees)
    """
    urls_vues   = charger_urls_vues()
    nouvelles   = [o for o in offres if o.get("url", "") not in urls_vues]
    nb_masquees = len(offres) - len(nouvelles)

    if nb_masquees > 0:
        logger.info(f"Déduplication : {nb_masquees} offre(s) déjà vue(s) masquée(s)")

    return nouvelles, nb_masquees


def marquer_offre_vue(url: str) -> None:
    """Marque une offre individuelle comme vue."""
    if not url:
        return
    urls = charger_urls_vues()
    urls.add(url)
    _sauvegarder_historique(urls)
    logger.debug(f"Offre marquée vue : {url[:60]}")


def marquer_toutes_vues(offres: list[dict]) -> int:
    """
    Marque toutes les offres d'une liste comme vues.

    Args:
        offres: Liste des offres à marquer

    Returns:
        int : Nombre de nouvelles URLs ajoutées
    """
    urls_avant = charger_urls_vues()
    urls_apres = urls_avant.copy()

    for offre in offres:
        url = offre.get("url", "")
        if url:
            urls_apres.add(url)

    nb_nouvelles = len(urls_apres) - len(urls_avant)
    _sauvegarder_historique(urls_apres)
    logger.info(f"{nb_nouvelles} nouvelles offres ajoutées à l'historique ({len(urls_apres)} total)")
    return nb_nouvelles


def reinitialiser_historique() -> None:
    """Supprime tout l'historique des offres vues (repart de zéro)."""
    if FICHIER_VUS.exists():
        FICHIER_VUS.unlink()
        logger.info("Historique des offres vues réinitialisé")


def statistiques() -> dict:
    """
    Retourne les statistiques de l'historique.

    Returns:
        dict : {count, mis_a_jour}
    """
    h = charger_historique()
    return {
        "count":      h.get("count", 0),
        "mis_a_jour": h.get("mis_a_jour", "jamais"),
    }
