"""
AUTO-AFRIT — GhostScraper (Scraper furtif)
==========================================
Ce module implémente la navigation web indétectable sur les plateformes d'emploi.

Stratégie multi-couches :
  1. Playwright + rebrowser-patches (Chrome réel en mode furtif)
  2. Fallback httpx + trafilatura (HTML statique)
  3. API France Travail (REST officielle, sans scraping)

Anti-détection :
  - Chrome réel (channel="chrome") au lieu de Chromium
  - rebrowser-patches pour neutraliser les fingerprints Playwright
  - Délais humains simulés (lecture, scroll, mouvements souris)
  - Rotation User-Agent + en-têtes HTTP cohérents

BTS SIO SLAM — Orléans, France — 2026
"""

from __future__ import annotations

import asyncio
import random
import time
from typing import Optional
from urllib.parse import urlencode

import httpx
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

try:
    import rebrowser_patches  # noqa: F401 — patche Playwright au niveau module
    from playwright.async_api import async_playwright, Page, Browser
    PLAYWRIGHT_DISPONIBLE = True
except ImportError:
    PLAYWRIGHT_DISPONIBLE = False
    logger.warning("Playwright / rebrowser-patches non disponible — fallback httpx uniquement.")

try:
    import trafilatura
    TRAFILATURA_DISPONIBLE = True
except ImportError:
    TRAFILATURA_DISPONIBLE = False
    logger.warning("Trafilatura non disponible — extraction HTML basique.")


# ==============================================================================
# Constantes
# ==============================================================================

# Délais humains simulés (en secondes)
DELAI_MIN_LECTURE  = 2.0
DELAI_MAX_LECTURE  = 6.0
DELAI_MIN_SCROLL   = 0.5
DELAI_MAX_SCROLL   = 1.5

# Pool de User-Agents réalistes (Chrome 124 sur Windows/Mac)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
]

# En-têtes HTTP cohérents avec un navigateur Chrome réel
EN_TETES_CHROME = {
    "Accept":           "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language":  "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding":  "gzip, deflate, br",
    "Connection":       "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest":   "document",
    "Sec-Fetch-Mode":   "navigate",
    "Sec-Fetch-Site":   "none",
    "Sec-Fetch-User":   "?1",
}


# ==============================================================================
# Classe principale GhostScraper
# ==============================================================================

class GhostScraper:
    """
    Scraper furtif multi-stratégie pour les plateformes d'emploi.
    Utilise Playwright + rebrowser-patches en priorité, avec fallback httpx.
    """

    def __init__(self) -> None:
        """Initialise le scraper."""
        self._user_agent = random.choice(USER_AGENTS)
        logger.info(f"GhostScraper initialisé — UA : {self._user_agent[:50]}...")

    # --------------------------------------------------------------------------
    # Méthode principale : scraper une URL d'offre d'emploi
    # --------------------------------------------------------------------------

    async def scraper_offre(self, url: str) -> str:
        """
        Récupère le contenu textuel complet d'une page d'offre d'emploi.
        Essaie Playwright en premier, puis fallback httpx si échec.

        Args:
            url: URL de la page d'offre à scraper

        Returns:
            str: Texte brut extrait de la page (prêt pour Gemini)
        """
        logger.info(f"Scraping : {url}")

        # Stratégie 1 : Playwright furtif (JavaScript supporté)
        if PLAYWRIGHT_DISPONIBLE:
            try:
                texte = await self._scraper_playwright(url)
                if texte and len(texte) > 200:
                    logger.success(f"Playwright OK — {len(texte)} caractères extraits")
                    return texte
            except Exception as e:
                logger.warning(f"Playwright échoué : {e} — fallback httpx")

        # Stratégie 2 : httpx + trafilatura (HTML statique)
        try:
            texte = await self._scraper_httpx(url)
            if texte and len(texte) > 100:
                logger.success(f"httpx OK — {len(texte)} caractères extraits")
                return texte
        except Exception as e:
            logger.error(f"httpx également échoué : {e}")

        return ""

    # --------------------------------------------------------------------------
    # Recherche d'offres par mots-clés
    # --------------------------------------------------------------------------

    async def rechercher_offres(
        self, mots_cles: str, localisation: str = "France", source: str = "france_travail"
    ) -> list[dict]:
        """
        Recherche des offres d'emploi par mots-clés.

        Args:
            mots_cles: Mots-clés de recherche (ex: "développeur Python")
            localisation: Localisation souhaitée
            source: Plateforme cible (france_travail, linkedin, indeed)

        Returns:
            list[dict]: Liste de dicts {titre, entreprise, url, description_courte}
        """
        logger.info(f"Recherche '{mots_cles}' sur {source}")

        if source == "france_travail":
            return await self._rechercher_france_travail(mots_cles, localisation)
        elif source == "linkedin":
            return await self._rechercher_linkedin(mots_cles, localisation)
        elif source == "indeed":
            return await self._rechercher_indeed(mots_cles, localisation)
        elif source == "adzuna":
            return await self._rechercher_adzuna(mots_cles, localisation)
        else:
            logger.error(f"Source inconnue : {source}")
            return []

    # --------------------------------------------------------------------------
    # Stratégie 1 : Playwright + rebrowser-patches
    # --------------------------------------------------------------------------

    async def _scraper_playwright(self, url: str) -> str:
        """
        Scraping via Chrome réel avec rebrowser-patches.
        Simule le comportement humain : délais, scroll, mouvements de souris.
        """
        async with async_playwright() as p:
            # Lancement de Chrome réel (non Chromium) pour passer les anti-bots
            navigateur: Browser = await p.chromium.launch(
                channel="chrome",           # Chrome réel installé sur la machine
                headless=True,              # Sans fenêtre visible
                args=[
                    "--no-sandbox",
                    "--disable-blink-features=AutomationControlled",
                ],
            )

            # Contexte avec User-Agent réaliste et viewport standard
            contexte = await navigateur.new_context(
                user_agent=self._user_agent,
                viewport={"width": 1920, "height": 1080},
                locale="fr-FR",
                timezone_id="Europe/Paris",
                extra_http_headers={
                    "Accept-Language": "fr-FR,fr;q=0.9",
                    "Sec-CH-UA": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
                    "Sec-CH-UA-Mobile": "?0",
                    "Sec-CH-UA-Platform": '"Windows"',
                },
            )

            page: Page = await contexte.new_page()

            try:
                # Navigation vers la page
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)

                # Simulation de lecture humaine (délai proportionnel)
                delai_lecture = random.uniform(DELAI_MIN_LECTURE, DELAI_MAX_LECTURE)
                await asyncio.sleep(delai_lecture)

                # Scroll progressif pour déclencher le contenu lazy-loaded
                await self._scroller_humain(page)

                # Extraction du texte visible (sans sélecteurs CSS fragiles)
                texte = await page.evaluate("() => document.body.innerText")
                return texte.strip()

            finally:
                await contexte.close()
                await navigateur.close()

    async def _scroller_humain(self, page: Page) -> None:
        """
        Simule un scroll humain progressif sur la page.
        Descend par paliers aléatoires avec des pauses.
        """
        hauteur_totale = await page.evaluate("() => document.body.scrollHeight")
        position_actuelle = 0

        while position_actuelle < hauteur_totale:
            # Incrément de scroll aléatoire (100-400px)
            increment = random.randint(100, 400)
            position_actuelle = min(position_actuelle + increment, hauteur_totale)

            await page.evaluate(f"window.scrollTo(0, {position_actuelle})")

            # Mouvement de souris aléatoire pour simuler la lecture
            x = random.randint(100, 1800)
            y = random.randint(100, 900)
            await page.mouse.move(x, y)

            # Pause entre les scrolls
            await asyncio.sleep(random.uniform(DELAI_MIN_SCROLL, DELAI_MAX_SCROLL))

    # --------------------------------------------------------------------------
    # Stratégie 2 : httpx + trafilatura (fallback HTML statique)
    # --------------------------------------------------------------------------

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=5))
    async def _scraper_httpx(self, url: str) -> str:
        """
        Scraping HTTP statique avec httpx + extraction intelligente via trafilatura.
        Utilisé en fallback si Playwright échoue ou n'est pas disponible.
        """
        en_tetes = {**EN_TETES_CHROME, "User-Agent": self._user_agent}

        async with httpx.AsyncClient(
            headers=en_tetes,
            follow_redirects=True,
            timeout=20.0,
        ) as client:
            reponse = await client.get(url)
            reponse.raise_for_status()

            html = reponse.text

        # Extraction du texte principal avec trafilatura
        if TRAFILATURA_DISPONIBLE:
            texte = trafilatura.extract(html, include_comments=False, include_tables=False)
            return texte or self._extraire_texte_basique(html)
        else:
            return self._extraire_texte_basique(html)

    def _extraire_texte_basique(self, html: str) -> str:
        """
        Extraction de texte basique sans librairie externe.
        Supprime les balises HTML et retourne le texte brut.
        """
        import re
        # Suppression des balises HTML
        texte = re.sub(r"<[^>]+>", " ", html)
        # Suppression des espaces multiples
        texte = re.sub(r"\s+", " ", texte)
        return texte.strip()

    # --------------------------------------------------------------------------
    # API France Travail (REST officielle — sans scraping)
    # --------------------------------------------------------------------------

    async def _rechercher_france_travail(
        self, mots_cles: str, localisation: str
    ) -> list[dict]:
        """
        Recherche d'offres via l'API publique France Travail.
        Documentation : https://francetravail.io/data/api/offres-emploi

        Nécessite : FRANCE_TRAVAIL_CLIENT_ID et FRANCE_TRAVAIL_CLIENT_SECRET
        dans .streamlit/secrets.toml
        """
        try:
            import streamlit as st

            # Récupération du token OAuth2 France Travail
            token = await self._get_token_france_travail(
                st.secrets.get("FRANCE_TRAVAIL_CLIENT_ID", ""),
                st.secrets.get("FRANCE_TRAVAIL_CLIENT_SECRET", ""),
            )

            if not token:
                logger.warning("Token France Travail indisponible — résultats vides")
                return []

            # Appel à l'API de recherche d'offres
            params = {
                "motsCles":   mots_cles,
                "lieuTravail": localisation[:5] if len(localisation) >= 5 else "",
                "range":      "0-9",          # 10 offres maxi par appel
            }
            url_api = f"https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search?{urlencode(params)}"

            async with httpx.AsyncClient(timeout=15.0) as client:
                reponse = await client.get(
                    url_api,
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                )
                reponse.raise_for_status()
                data = reponse.json()

            offres = []
            for item in data.get("resultats", []):
                offres.append({
                    "titre":             item.get("intitule", ""),
                    "entreprise":        item.get("entreprise", {}).get("nom", "Non précisé"),
                    "localisation":      item.get("lieuTravail", {}).get("libelle", ""),
                    "description_courte": item.get("description", "")[:300],
                    "url":               item.get("origineOffre", {}).get("urlOrigine", ""),
                    "source":            "France Travail",
                })

            logger.success(f"France Travail : {len(offres)} offres trouvées")
            return offres

        except Exception as e:
            logger.error(f"Erreur API France Travail : {e}")
            return []

    async def _get_token_france_travail(self, client_id: str, client_secret: str) -> Optional[str]:
        """
        Obtient un token OAuth2 pour l'API France Travail.
        Le token est valide 1500 secondes (~25 minutes).
        """
        if not client_id or not client_secret:
            return None

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                reponse = await client.post(
                    "https://entreprise.francetravail.fr/connexion/oauth2/access_token"
                    "?realm=%2Fpartenaire",
                    data={
                        "grant_type":    "client_credentials",
                        "client_id":     client_id,
                        "client_secret": client_secret,
                        "scope": "api_offresdemploiv2 o2dsoffre",
                    },
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                reponse.raise_for_status()
                return reponse.json().get("access_token")
        except Exception as e:
            logger.error(f"Erreur token France Travail : {e}")
            return None

    # --------------------------------------------------------------------------
    # Recherche LinkedIn (Playwright requis)
    # --------------------------------------------------------------------------

    async def _rechercher_linkedin(
        self, mots_cles: str, localisation: str
    ) -> list[dict]:
        """
        Recherche d'offres LinkedIn via Playwright.
        LinkedIn nécessite une session authentifiée pour les résultats complets.
        Version publique limitée aux offres visibles sans connexion.
        """
        url_recherche = (
            f"https://www.linkedin.com/jobs/search/?"
            f"keywords={mots_cles.replace(' ', '%20')}"
            f"&location={localisation.replace(' ', '%20')}"
            f"&f_TPR=r86400"  # Offres des dernières 24h
        )

        try:
            texte_page = await self.scraper_offre(url_recherche)
            # L'extraction sémantique sera faite par GeminiBrain
            # On retourne le texte brut pour que l'IA parse les offres
            return [{"texte_brut": texte_page, "source": "LinkedIn", "url": url_recherche}]
        except Exception as e:
            logger.error(f"Erreur LinkedIn : {e}")
            return []

    # --------------------------------------------------------------------------
    # Recherche Indeed (Playwright requis — DataDome)
    # --------------------------------------------------------------------------

    async def _rechercher_indeed(
        self, mots_cles: str, localisation: str
    ) -> list[dict]:
        """
        Indeed utilise DataDome (anti-bot fort) et a supprimé son flux RSS public.
        Cette méthode retourne une liste vide avec un message d'avertissement.
        Recommandation : utiliser Adzuna ou France Travail à la place.
        """
        logger.warning(
            "Indeed : scraping bloqué (DataDome) et RSS supprimé. "
            "Utilisez Adzuna ou France Travail à la place."
        )
        return []

    # --------------------------------------------------------------------------
    # Recherche Adzuna — API gratuite pour emplois en France
    # --------------------------------------------------------------------------

    async def _rechercher_adzuna(
        self, mots_cles: str, localisation: str,
        app_id: str = "", app_key: str = ""
    ) -> list[dict]:
        """
        Recherche via l'API Adzuna (gratuit, 250 req/mois sans CB).
        
        Inscription : https://developer.adzuna.com/
        Documentation : https://api.adzuna.com/v1/doc
        
        Args:
            mots_cles:   Termes de recherche
            localisation: Ville ou région
            app_id:      Adzuna App ID (depuis secrets.toml)
            app_key:     Adzuna App Key (depuis secrets.toml)
        """
        import streamlit as st

        # Récupération des clés depuis les secrets Streamlit
        _app_id  = app_id  or st.secrets.get("ADZUNA_APP_ID", "")
        _app_key = app_key or st.secrets.get("ADZUNA_APP_KEY", "")

        if not _app_id or not _app_key:
            logger.warning(
                "Adzuna : clés API manquantes (ADZUNA_APP_ID / ADZUNA_APP_KEY). "
                "Inscrivez-vous gratuitement sur developer.adzuna.com"
            )
            return []

        url_api = "https://api.adzuna.com/v1/api/jobs/fr/search/1"
        params = {
            "app_id":          _app_id,
            "app_key":         _app_key,
            "what":            mots_cles,
            "where":           localisation,
            "results_per_page": 10,
            "content-type":    "application/json",
            "sort_by":         "date",
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                reponse = await client.get(url_api, params=params)
                reponse.raise_for_status()
                data = reponse.json()

            offres = []
            for job in data.get("results", []):
                offres.append({
                    "titre":             job.get("title", ""),
                    "entreprise":        job.get("company", {}).get("display_name", "Non précisé"),
                    "localisation":      job.get("location", {}).get("display_name", localisation),
                    "description_courte": job.get("description", "")[:400],
                    "url":               job.get("redirect_url", ""),
                    "source":            "Adzuna",
                })

            logger.success(f"Adzuna : {len(offres)} offres trouvées")
            return offres

        except httpx.HTTPStatusError as e:
            logger.error(f"Adzuna API HTTP {e.response.status_code} : {e}")
            return []
        except Exception as e:
            logger.error(f"Adzuna API échoué : {e}")
            return []


# ==============================================================================
# Utilitaire : lancement asynchrone depuis du code synchrone (Streamlit)
# ==============================================================================

def scraper_sync(url: str) -> str:
    """
    Wrapper synchrone pour appeler le scraper asynchrone depuis Streamlit.
    Crée une boucle d'événements si nécessaire.
    """
    scraper = GhostScraper()
    try:
        boucle = asyncio.get_event_loop()
        if boucle.is_running():
            # Dans Streamlit, la boucle est déjà active — utiliser asyncio.ensure_future
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, scraper.scraper_offre(url))
                return future.result(timeout=60)
        else:
            return boucle.run_until_complete(scraper.scraper_offre(url))
    except Exception as e:
        logger.error(f"Erreur scraper_sync : {e}")
        return ""


def rechercher_sync(mots_cles: str, localisation: str, source: str) -> list[dict]:
    """
    Wrapper synchrone pour la recherche d'offres depuis Streamlit.
    """
    scraper = GhostScraper()
    try:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(
                asyncio.run,
                scraper.rechercher_offres(mots_cles, localisation, source)
            )
            return future.result(timeout=60)
    except Exception as e:
        logger.error(f"Erreur rechercher_sync : {e}")
        return []
