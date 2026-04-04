"""
AUTO-AFRIT — Cerveau IA (GeminiBrain) — Dual Provider
======================================================
Pipeline anti-hallucination en 3 étapes :
  1. EXTRACT  : Extraction des faits du CV → JSON source de vérité
  2. SCORE    : Scoring CV vs offre → score 0-100 + gaps
  3. REWRITE  : Réécriture contrainte aux faits (jamais d'invention)

STRATÉGIE DUAL PROVIDER (fallback automatique) :
  ┌─────────────────────────────────────────────────────┐
  │  1. Groq (llama-3.3-70b) — PRIMARY                  │
  │     14 400 req/jour gratuit — ultra-rapide           │
  │         ↓ si erreur (429 / quota / indispo)          │
  │  2. Gemini (gemini-2.0-flash-lite) — FALLBACK        │
  │     1 500 req/jour gratuit — API Google              │
  └─────────────────────────────────────────────────────┘

BTS SIO SLAM — Orléans, France — 2026
"""

from __future__ import annotations

import json
import re
import time
from enum import Enum
from pathlib import Path

import streamlit as st
from loguru import logger
from pydantic import BaseModel, Field, ValidationError
from tenacity import retry, stop_after_attempt, wait_exponential

# --- SDK Groq (provider principal) ---
try:
    from groq import Groq
    _GROQ_DISPO = True
except ImportError:
    _GROQ_DISPO = False
    logger.warning("groq non installé — pip install groq")

# --- SDK Google Gemini (fallback) ---
try:
    from google import genai as google_genai
    _GEMINI_DISPO = True
except ImportError:
    _GEMINI_DISPO = False
    logger.warning("google-genai non installé — pip install google-genai")


# ==============================================================================
# Énumération des providers disponibles
# ==============================================================================

class Provider(str, Enum):
    GROQ   = "groq"
    GEMINI = "gemini"


# ==============================================================================
# Schémas Pydantic — validation des réponses IA
# ==============================================================================

class FactListCV(BaseModel):
    """Faits extraits du CV — source de vérité immuable."""
    competences:  list[str]  = Field(default_factory=list)
    experiences:  list[dict] = Field(default_factory=list)
    formations:   list[dict] = Field(default_factory=list)
    langues:      list[str]  = Field(default_factory=list)
    soft_skills:  list[str]  = Field(default_factory=list)


class ResultatScore(BaseModel):
    """Résultat du scoring d'une offre."""
    score:          int       = Field(ge=0, le=100)
    gaps:           list[str] = Field(default_factory=list)
    points_forts:   list[str] = Field(default_factory=list)
    recommandation: str       = Field(default="")


class ResultatRewrite(BaseModel):
    """Documents réécrits par l'IA."""
    lettre_motivation:       str       = Field(default="")
    cv_adapte:               str       = Field(default="")
    modifications_apportees: list[str] = Field(default_factory=list)


# ==============================================================================
# Utilitaires
# ==============================================================================

def _charger_prompt(nom_fichier: str) -> str:
    """Charge un prompt depuis assets/prompts/."""
    chemin = Path(__file__).parent.parent / "assets" / "prompts" / nom_fichier
    if chemin.exists():
        return chemin.read_text(encoding="utf-8")
    logger.warning(f"Prompt introuvable : {chemin}")
    return ""


def _nettoyer_json(texte: str) -> str:
    """Extrait uniquement le JSON de la réponse (supprime les backticks markdown)."""
    texte = texte.strip()
    texte = re.sub(r"^```(?:json)?\s*", "", texte, flags=re.IGNORECASE | re.MULTILINE)
    texte = re.sub(r"\s*```\s*$", "", texte, flags=re.MULTILINE)
    return texte.strip()


# ==============================================================================
# Classe principale GeminiBrain — Dual Provider (Groq → Gemini)
# ==============================================================================

class GeminiBrain:
    """
    Interface IA unifiée avec fallback automatique :
      - Provider principal : Groq (llama-3.3-70b-versatile) — 14 400 req/jour
      - Fallback          : Gemini (gemini-2.0-flash-lite)   — 1 500 req/jour
    """

    # Modèles utilisés
    GROQ_MODEL   = "llama-3.3-70b-versatile"
    GEMINI_MODEL = "gemini-2.0-flash-lite"

    def __init__(self, api_key: str, groq_key: str = "") -> None:
        """
        Initialise les deux providers.

        Args:
            api_key:  Clé API Google Gemini (fallback)
            groq_key: Clé API Groq (provider principal)
        """
        self.gemini_key = api_key.strip() if api_key else ""
        self.groq_key   = groq_key.strip() if groq_key else ""

        # Initialisation du client Groq
        self._groq_client = None
        if self.groq_key and _GROQ_DISPO:
            try:
                self._groq_client = Groq(api_key=self.groq_key)
                logger.info(f"Provider GROQ prêt — {self.GROQ_MODEL}")
            except Exception as e:
                logger.warning(f"Groq init échoué : {e}")

        # Initialisation du client Gemini
        self._gemini_client = None
        if self.gemini_key and _GEMINI_DISPO:
            try:
                self._gemini_client = google_genai.Client(api_key=self.gemini_key)
                logger.info(f"Provider GEMINI prêt — {self.GEMINI_MODEL}")
            except Exception as e:
                logger.warning(f"Gemini init échoué : {e}")

        if not self._groq_client and not self._gemini_client:
            raise ValueError(
                "Aucun provider IA disponible. "
                "Configurez au moins une clé API (Groq ou Gemini)."
            )

        # Provider actif (affiché dans l'UI)
        self.provider_actif = (
            Provider.GROQ if self._groq_client else Provider.GEMINI
        )

    # --------------------------------------------------------------------------
    # ÉTAPE 1 : EXTRACT
    # --------------------------------------------------------------------------

    def extraire_cv(self, texte_cv: str) -> FactListCV:
        """Extrait les faits du CV en JSON structuré — source de vérité immuable."""
        if not texte_cv or len(texte_cv.strip()) < 50:
            raise ValueError(
                "Le texte extrait du CV est trop court. "
                "Votre PDF est probablement un scan image sans couche texte. "
                "Utilisez un PDF exporté depuis Word, LibreOffice ou Google Docs."
            )

        logger.info(f"Extraction CV — {len(texte_cv)} caractères")
        prompt_template = _charger_prompt("extract_cv.txt")
        if not prompt_template:
            raise FileNotFoundError("Prompt extract_cv.txt introuvable.")

        prompt = (
            prompt_template.format(texte_cv=texte_cv[:12000])
            + "\n\nIMPORTANT : Réponds UNIQUEMENT en JSON valide, sans texte ni balises markdown."
        )

        try:
            reponse = self._appeler_ia(prompt)
            donnees = json.loads(reponse)
            fact_list = FactListCV(**donnees)
            logger.success(f"CV extrait — {len(fact_list.competences)} compétences")
            return fact_list
        except json.JSONDecodeError as e:
            logger.error(f"JSON invalide (extraction CV) : {e}")
            raise ValueError(f"L'IA n'a pas retourné un JSON valide : {e}")
        except ValidationError as e:
            logger.error(f"Validation Pydantic (extraction CV) : {e}")
            return FactListCV()

    # --------------------------------------------------------------------------
    # ÉTAPE 2 : SCORE
    # --------------------------------------------------------------------------

    def calculer_score(self, fact_list: FactListCV, texte_offre: str) -> ResultatScore:
        """Calcule le score de compatibilité CV/offre (0-100)."""
        logger.info("Scoring — calcul de compatibilité CV/offre")
        prompt_template = _charger_prompt("score_job.txt")

        prompt = (
            prompt_template.format(
                fact_list=json.dumps(fact_list.dict(), ensure_ascii=False, indent=2),
                texte_offre=texte_offre[:8000],
            )
            + "\n\nIMPORTANT : Réponds UNIQUEMENT en JSON valide, sans texte ni balises markdown."
        )

        try:
            reponse = self._appeler_ia(prompt)
            donnees = json.loads(reponse)
            if "score" in donnees:
                donnees["score"] = max(0, min(100, int(donnees["score"])))
            return ResultatScore(**donnees)
        except (json.JSONDecodeError, ValidationError) as e:
            logger.error(f"Erreur scoring : {e}")
            return ResultatScore(score=0, gaps=["Erreur d'analyse — réessayez."])

    # --------------------------------------------------------------------------
    # ÉTAPE 3 : REWRITE
    # --------------------------------------------------------------------------

    def reecrire_documents(
        self,
        fact_list:      FactListCV,
        texte_offre:    str,
        gaps:           list[str],
        nom_candidat:   str = "Le candidat",
        nom_poste:      str = "ce poste",
        nom_entreprise: str = "votre entreprise",
    ) -> ResultatRewrite:
        """Génère lettre + CV adapté — CONTRAINTE : uniquement les faits du CV."""
        logger.info(f"Réécriture — {nom_poste} @ {nom_entreprise}")
        prompt_template = _charger_prompt("rewrite_doc.txt")

        prompt = (
            prompt_template.format(
                fact_list=json.dumps(fact_list.dict(), ensure_ascii=False, indent=2),
                texte_offre=texte_offre[:6000],
                gaps=json.dumps(gaps, ensure_ascii=False),
                nom_candidat=nom_candidat,
                nom_poste=nom_poste,
                nom_entreprise=nom_entreprise,
            )
            + "\n\nIMPORTANT : Réponds UNIQUEMENT en JSON valide, sans texte ni balises markdown."
        )

        try:
            reponse = self._appeler_ia(prompt)
            donnees = json.loads(reponse)
            resultat = ResultatRewrite(**donnees)
            self._valider_absence_hallucination(resultat, fact_list)
            return resultat
        except (json.JSONDecodeError, ValidationError) as e:
            logger.error(f"Erreur réécriture : {e}")
            return ResultatRewrite()

    # --------------------------------------------------------------------------
    # Validation anti-hallucination (non bloquante)
    # --------------------------------------------------------------------------

    def _valider_absence_hallucination(
        self, resultat: ResultatRewrite, fact_list: FactListCV
    ) -> None:
        """Vérifie qu'aucun fait inventé ne s'est glissé dans le document généré."""
        if not resultat.lettre_motivation:
            return
        prompt = (
            f"Faits autorisés : {json.dumps(fact_list.dict(), ensure_ascii=False)}\n"
            f"Texte : {resultat.lettre_motivation[:1000]}\n"
            'Réponds UNIQUEMENT en JSON : {"hallucination_detectee": true/false, "details": "..."}'
        )
        try:
            reponse = self._appeler_ia(prompt)
            audit = json.loads(reponse)
            if audit.get("hallucination_detectee"):
                logger.warning(f"⚠️ Hallucination : {audit.get('details', '')}")
        except Exception as e:
            logger.debug(f"Validation anti-hallucination ignorée : {e}")

    # --------------------------------------------------------------------------
    # Routeur principal — Groq d'abord, puis Gemini en fallback
    # --------------------------------------------------------------------------

    def _appeler_ia(self, prompt: str) -> str:
        """
        Routeur intelligent : essaie Groq, bascule sur Gemini si nécessaire.

        Ordre de priorité :
          1. Groq (llama-3.3-70b) — rapide, 14 400 req/jour
          2. Gemini (gemini-2.0-flash-lite) — fallback, 1 500 req/jour
        """
        # Tentative avec Groq (provider principal)
        if self._groq_client:
            try:
                resultat = self._appeler_groq(prompt)
                self.provider_actif = Provider.GROQ
                return resultat
            except Exception as e:
                erreur_groq = str(e)
                logger.warning(
                    f"Groq indisponible ({type(e).__name__}) "
                    f"— bascule sur Gemini : {erreur_groq[:80]}"
                )

        # Fallback sur Gemini
        if self._gemini_client:
            try:
                resultat = self._appeler_gemini(prompt)
                self.provider_actif = Provider.GEMINI
                logger.info("Réponse obtenue via Gemini (fallback)")
                return resultat
            except Exception as e:
                logger.error(f"Gemini aussi indisponible : {e}")
                raise

        raise RuntimeError("Aucun provider IA disponible — vérifiez vos clés API.")

    # --------------------------------------------------------------------------
    # Appel Groq (llama-3.3-70b-versatile)
    # --------------------------------------------------------------------------

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=1, min=3, max=10),
        reraise=True,
    )
    def _appeler_groq(self, prompt: str) -> str:
        """
        Appel au modèle Groq avec l'API OpenAI-compatible.
        Utilise llama-3.3-70b-versatile — excellent pour le JSON structuré.
        """
        completion = self._groq_client.chat.completions.create(
            model=self.GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Tu es un assistant RH expert. "
                        "Tu répondras TOUJOURS en JSON valide uniquement, "
                        "sans texte avant ni après, sans balises markdown."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=8192,
            response_format={"type": "json_object"},  # Groq force le JSON natif
        )
        texte = completion.choices[0].message.content
        return _nettoyer_json(texte)

    # --------------------------------------------------------------------------
    # Appel Gemini (gemini-2.0-flash-lite) — fallback
    # --------------------------------------------------------------------------

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=2, min=15, max=45),  # Attend plus longtemps (429)
        reraise=True,
    )
    def _appeler_gemini(self, prompt: str) -> str:
        """
        Fallback vers Gemini si Groq est indisponible.
        Attente plus longue entre les tentatives (gestion des 429).
        """
        reponse = self._gemini_client.models.generate_content(
            model=self.GEMINI_MODEL,
            contents=prompt,
        )
        return _nettoyer_json(reponse.text)


# ==============================================================================
# Fonctions module-level avec cache Streamlit (safe)
# ==============================================================================

@st.cache_data(ttl=3600, show_spinner=False)
def extraire_cv_cache(texte_cv: str, groq_key: str, gemini_key: str) -> dict:
    """Extraction CV avec cache — évite les appels redondants."""
    cerveau = GeminiBrain(api_key=gemini_key, groq_key=groq_key)
    fact_list = cerveau.extraire_cv(texte_cv)
    return fact_list.dict()


@st.cache_data(ttl=3600, show_spinner=False)
def scorer_offre_cache(
    fact_list_dict: dict, texte_offre: str, groq_key: str, gemini_key: str
) -> dict:
    """Scoring avec cache."""
    cerveau   = GeminiBrain(api_key=gemini_key, groq_key=groq_key)
    fact_list = FactListCV(**fact_list_dict)
    resultat  = cerveau.calculer_score(fact_list, texte_offre)
    return resultat.dict()


# ==============================================================================
# Fonction publique principale
# ==============================================================================

def calculate_match(
    cv_text: str, job_text: str, api_key: str, groq_key: str = ""
) -> dict:
    """
    Calcule le score de compatibilité CV/offre avec fallback automatique.

    Args:
        cv_text:  Texte brut du CV
        job_text: Texte brut de l'offre
        api_key:  Clé Gemini (fallback)
        groq_key: Clé Groq (provider principal)

    Returns:
        dict : {score, gaps, points_forts, recommandation, fact_list, provider}
    """
    try:
        fact_dict  = extraire_cv_cache(cv_text, groq_key, api_key)
        score_dict = scorer_offre_cache(fact_dict, job_text, groq_key, api_key)
        return {
            "score":          score_dict.get("score", 0),
            "gaps":           score_dict.get("gaps", []),
            "points_forts":   score_dict.get("points_forts", []),
            "recommandation": score_dict.get("recommandation", ""),
            "fact_list":      fact_dict,
        }
    except Exception as e:
        logger.error(f"Erreur calculate_match : {e}")
        return {
            "score": 0, "gaps": [], "points_forts": [],
            "recommandation": str(e), "fact_list": {},
        }
