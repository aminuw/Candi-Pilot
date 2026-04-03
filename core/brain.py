"""
AUTO-AFRIT — Cerveau IA (GeminiBrain)
======================================
Ce module encapsule tous les appels à l'API Google Gemini.
Il implémente le pipeline anti-hallucination en 3 étapes :
  1. EXTRACT  : Extraction des faits bruts du CV → JSON source de vérité
  2. SCORE    : Comparaison CV vs offre → score 0-100 + liste de gaps
  3. REWRITE  : Réécriture contrainte aux faits extraits → lettre + CV adapté

BTS SIO SLAM — Orléans, France — 2026
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Optional

import streamlit as st
from loguru import logger
from pydantic import BaseModel, Field, ValidationError
from tenacity import retry, stop_after_attempt, wait_exponential

try:
    import google.generativeai as genai
except ImportError:
    genai = None  # Permet de charger le module sans crash si absent


# ==============================================================================
# Schémas de validation Pydantic — garantissent la structure des réponses IA
# ==============================================================================

class FactListCV(BaseModel):
    """Schéma des faits extraits du CV — source de vérité immuable."""
    competences: list[str] = Field(default_factory=list)
    experiences: list[dict] = Field(default_factory=list)
    formations: list[dict] = Field(default_factory=list)
    langues: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)


class ResultatScore(BaseModel):
    """Schéma du résultat de scoring d'une offre."""
    score: int = Field(ge=0, le=100, description="Score de compatibilité 0-100")
    gaps: list[str] = Field(default_factory=list, description="Compétences manquantes")
    points_forts: list[str] = Field(default_factory=list, description="Points forts du candidat pour ce poste")
    recommandation: str = Field(default="", description="Conseil personnalisé pour la candidature")


class ResultatRewrite(BaseModel):
    """Schéma du document réécrit par l'IA."""
    lettre_motivation: str = Field(default="")
    cv_adapte: str = Field(default="")
    modifications_apportees: list[str] = Field(default_factory=list)


# ==============================================================================
# Chargement des prompts versionnés depuis les fichiers .txt
# ==============================================================================

def _charger_prompt(nom_fichier: str) -> str:
    """
    Charge un prompt depuis le répertoire assets/prompts/.
    Les prompts sont versionnés séparément du code pour faciliter les ajustements.
    """
    chemin = Path(__file__).parent.parent / "assets" / "prompts" / nom_fichier
    if chemin.exists():
        return chemin.read_text(encoding="utf-8")
    logger.warning(f"Prompt introuvable : {chemin} — utilisation du prompt par défaut.")
    return ""


# ==============================================================================
# Classe principale GeminiBrain
# ==============================================================================

class GeminiBrain:
    """
    Interface unifiée vers Google Gemini 1.5 Flash.
    Implémente le pipeline Extract → Score → Rewrite avec protection anti-hallucination.
    """

    def __init__(self, api_key: str) -> None:
        """
        Initialise le client Gemini avec la clé API fournie.

        Args:
            api_key: Clé API Google Gemini (depuis st.secrets ou .env)
        """
        if genai is None:
            raise ImportError("Le package google-generativeai n'est pas installé.")

        # Configuration de l'API Gemini
        genai.configure(api_key=api_key)

        # Modèle principal — Gemini 1.5 Flash (gratuit, rapide)
        self.modele = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            generation_config={
                "temperature": 0.2,       # Faible créativité = moins d'hallucinations
                "top_p": 0.95,
                "top_k": 40,
                "max_output_tokens": 8192,
                "response_mime_type": "application/json",  # Toujours du JSON
            }
        )

        logger.info("GeminiBrain initialisé avec Gemini 1.5 Flash.")

    # --------------------------------------------------------------------------
    # ÉTAPE 1 : EXTRACT — Extraction des faits du CV
    # --------------------------------------------------------------------------

    @st.cache_data(ttl=3600, show_spinner=False)
    def extraire_cv(_self, texte_cv: str) -> FactListCV:
        """
        Extrait les faits bruts du CV sous forme de JSON structuré.
        Ce JSON devient la SOURCE DE VÉRITÉ pour toutes les étapes suivantes.

        Args:
            texte_cv: Contenu textuel brut du PDF CV

        Returns:
            FactListCV: Objet Pydantic contenant les faits validés
        """
        # Calcul du hash pour le cache (évite les appels redondants)
        _hash = hashlib.md5(texte_cv.encode()).hexdigest()
        logger.info(f"Extraction CV — hash={_hash[:8]}")

        # Chargement du prompt versionné
        prompt_template = _charger_prompt("extract_cv.txt")
        prompt = prompt_template.format(texte_cv=texte_cv)

        try:
            reponse = _self._appeler_gemini(prompt)
            donnees = json.loads(reponse)
            return FactListCV(**donnees)
        except (json.JSONDecodeError, ValidationError) as e:
            logger.error(f"Erreur extraction CV : {e}")
            # Retour d'un objet vide plutôt que de crasher
            return FactListCV()

    # --------------------------------------------------------------------------
    # ÉTAPE 2 : SCORE — Calcul du score de compatibilité
    # --------------------------------------------------------------------------

    @st.cache_data(ttl=3600, show_spinner=False)
    def calculer_score(_self, fact_list: FactListCV, texte_offre: str) -> ResultatScore:
        """
        Calcule le score de compatibilité entre le profil CV et l'offre d'emploi.

        Args:
            fact_list: Faits extraits du CV (source de vérité)
            texte_offre: Texte brut de l'offre d'emploi

        Returns:
            ResultatScore: Score 0-100 + compétences manquantes + conseils
        """
        # Construction d'un identifiant de cache unique
        _hash_cv  = hashlib.md5(str(fact_list.dict()).encode()).hexdigest()[:8]
        _hash_job = hashlib.md5(texte_offre.encode()).hexdigest()[:8]
        logger.info(f"Scoring — cv={_hash_cv} / offre={_hash_job}")

        prompt_template = _charger_prompt("score_job.txt")
        prompt = prompt_template.format(
            fact_list=json.dumps(fact_list.dict(), ensure_ascii=False, indent=2),
            texte_offre=texte_offre
        )

        try:
            reponse = _self._appeler_gemini(prompt)
            donnees = json.loads(reponse)
            return ResultatScore(**donnees)
        except (json.JSONDecodeError, ValidationError) as e:
            logger.error(f"Erreur scoring : {e}")
            return ResultatScore(score=0, gaps=["Erreur d'analyse — réessayez."])

    # --------------------------------------------------------------------------
    # ÉTAPE 3 : REWRITE — Réécriture contrainte aux faits du CV
    # --------------------------------------------------------------------------

    def reecrire_documents(
        self,
        fact_list: FactListCV,
        texte_offre: str,
        gaps: list[str],
        nom_candidat: str = "Le candidat",
        nom_poste: str = "ce poste",
        nom_entreprise: str = "votre entreprise",
    ) -> ResultatRewrite:
        """
        Génère une lettre de motivation et un CV adapté.
        CONTRAINTE ABSOLUE : aucune compétence inventée — uniquement {fact_list}.

        Args:
            fact_list: Faits validés du CV (seule source autorisée pour l'IA)
            texte_offre: Description de l'offre cible
            gaps: Compétences manquantes identifiées à l'étape Score
            nom_candidat: Nom du candidat pour personnaliser la lettre
            nom_poste: Intitulé du poste visé
            nom_entreprise: Nom de l'entreprise cible

        Returns:
            ResultatRewrite: Lettre de motivation + CV adapté + liste des modifications
        """
        logger.info(f"Réécriture pour : {nom_poste} @ {nom_entreprise}")

        prompt_template = _charger_prompt("rewrite_doc.txt")
        prompt = prompt_template.format(
            fact_list=json.dumps(fact_list.dict(), ensure_ascii=False, indent=2),
            texte_offre=texte_offre,
            gaps=json.dumps(gaps, ensure_ascii=False),
            nom_candidat=nom_candidat,
            nom_poste=nom_poste,
            nom_entreprise=nom_entreprise,
        )

        try:
            reponse = self._appeler_gemini(prompt)
            donnees = json.loads(reponse)
            resultat = ResultatRewrite(**donnees)

            # --- VALIDATION ANTI-HALLUCINATION ---
            # Vérifie que le texte généré ne contient pas des inventions
            self._valider_absence_hallucination(resultat, fact_list)

            return resultat
        except (json.JSONDecodeError, ValidationError) as e:
            logger.error(f"Erreur réécriture : {e}")
            return ResultatRewrite()

    # --------------------------------------------------------------------------
    # Validation finale anti-hallucination
    # --------------------------------------------------------------------------

    def _valider_absence_hallucination(
        self, resultat: ResultatRewrite, fact_list: FactListCV
    ) -> None:
        """
        Appel Gemini supplémentaire pour vérifier qu'aucun fait inventé
        ne s'est glissé dans le texte généré.
        Log un avertissement si c'est le cas (ne bloque pas la génération).
        """
        prompt_validation = f"""
Tu es un auditeur IA strict. Voici la liste des SEULS faits autorisés sur le candidat :
{json.dumps(fact_list.dict(), ensure_ascii=False, indent=2)}

Voici un texte généré :
{resultat.lettre_motivation[:2000]}

Réponds en JSON : {{"hallucination_detectee": true/false, "details": "..."}}
Si le texte mentionne des compétences ou expériences ABSENTES de la liste ci-dessus,
hallucination_detectee doit être true.
"""
        try:
            reponse = self._appeler_gemini(prompt_validation)
            audit = json.loads(reponse)
            if audit.get("hallucination_detectee"):
                logger.warning(
                    f"⚠️ Hallucination potentielle détectée : {audit.get('details', '')}"
                )
        except Exception as e:
            logger.error(f"Erreur validation anti-hallucination : {e}")

    # --------------------------------------------------------------------------
    # Appel bas niveau à l'API Gemini avec retry automatique
    # --------------------------------------------------------------------------

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _appeler_gemini(self, prompt: str) -> str:
        """
        Appel bas niveau à l'API Gemini avec gestion des erreurs et retry.
        Décore automatiquement les appels avec 3 tentatives en cas d'échec réseau.

        Args:
            prompt: Le prompt complet à envoyer à Gemini

        Returns:
            str: Texte de la réponse Gemini (JSON attendu)

        Raises:
            Exception: Si les 3 tentatives échouent
        """
        try:
            reponse = self.modele.generate_content(prompt)
            return reponse.text
        except Exception as e:
            logger.error(f"Erreur API Gemini : {e}")
            raise


# ==============================================================================
# Fonction utilitaire : calcul du score simplifié (interface publique)
# ==============================================================================

def calculate_match(cv_text: str, job_text: str, api_key: str) -> dict:
    """
    Fonction publique simplifiée pour calculer le score de compatibilité.
    Entrée : texte brut CV + texte offre → Sortie : dictionnaire de résultats.

    Args:
        cv_text: Texte brut du CV
        job_text: Texte brut de l'offre d'emploi
        api_key: Clé API Gemini

    Returns:
        dict avec clés : score, gaps, points_forts, recommandation, fact_list
    """
    try:
        cerveau = GeminiBrain(api_key=api_key)
        fact_list = cerveau.extraire_cv(cv_text)
        resultat  = cerveau.calculer_score(fact_list, job_text)
        return {
            "score":          resultat.score,
            "gaps":           resultat.gaps,
            "points_forts":   resultat.points_forts,
            "recommandation": resultat.recommandation,
            "fact_list":      fact_list.dict(),
        }
    except Exception as e:
        logger.error(f"Erreur calculate_match : {e}")
        return {"score": 0, "gaps": [], "points_forts": [], "recommandation": str(e), "fact_list": {}}
