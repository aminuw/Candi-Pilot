# 🤖 AGENTS.md — Mémoire Vive du Projet AUTO-AFRIT
> **Usage :** Ce fichier est lu en priorité par tout agent IA intervenant sur ce projet.
> Il contient l'état technique, les décisions d'architecture et les contraintes du projet.

---

## 📌 CONTEXTE DU PROJET

| Champ | Valeur |
|---|---|
| **Nom du projet** | auto-afrit |
| **Type** | Outil d'automatisation de recherche d'emploi |
| **Contexte** | Projet de fin d'études — BTS SIO SLAM — Orléans, 2026 |
| **Auteur** | À compléter |
| **Déploiement** | Local (WAMP) + Streamlit Cloud (optionnel, gratuit) |
| **Langue du code** | Python 3.13+ |
| **Langue des commentaires** | Français (exigence jury BTS) |

---

## 🏗️ ARCHITECTURE MODULAIRE

```
auto-afrit/
├── app.py                      # Point d'entrée Streamlit — UI + orchestration
├── AGENTS.md                   # Ce fichier — mémoire du projet
├── requirements.txt            # Dépendances pip
├── .streamlit/
│   └── secrets.toml            # Clés API locales (JAMAIS committé sur Git)
├── core/
│   ├── scraper.py              # GhostScraper — Playwright + httpx fallback
│   ├── brain.py                # GeminiBrain — Dual Provider (Groq → Gemini)
│   ├── google_api.py           # GoogleService — Sheets + Gmail OAuth2
│   ├── pdf_engine.py           # Génération PDF via fpdf2
│   └── session_manager.py      # SessionManager — État Streamlit typé
└── assets/
    └── prompts/                # Prompts versionnés
        ├── extract_cv.txt
        ├── score_job.txt
        └── rewrite_doc.txt
```

---

## 🔑 DÉCISIONS D'ARCHITECTURE (à ne pas modifier sans raison)

### 1. Anti-Détection Scraping
- **Choix :** `rebrowser-patches` + Playwright en mode `channel="chrome"` (Chrome réel, pas Chromium)
- **Raison :** `playwright-stealth` n'est plus maintenu. Les systèmes Akamai/DataDome détectent Chromium.
- **Fallback :** Si Playwright échoue → `httpx` + `trafilatura` pour extraction HTML statique
- **France Travail :** Utiliser l'API publique officielle (pas de scraping nécessaire)

### 2. Pipeline IA Anti-Hallucination (Extract → Score → Augment)
```
CV_PDF → [IA: extract_cv.txt] → fact_list (JSON) ← SOURCE DE VÉRITÉ IMMUABLE
fact_list + job_text → [IA: score_job.txt] → score (0-100) + gap_list
fact_list + gap_list → [IA: rewrite_doc.txt] → lettre/cv adapté
```
- **Contrainte absolue :** Le prompt `rewrite_doc.txt` contient : *"Tu ne peux JAMAIS inventer une compétence absente de {fact_list}"*
- **Validation finale :** Un appel IA supplémentaire vérifie l'absence d'hallucination

### 3. Dual Provider IA (Groq principal → Gemini fallback)
```
Groq (llama-3.3-70b-versatile)   ← PRIMARY  — 14 400 req/jour gratuit
        ↓ si 429 / quota / erreur
Gemini (gemini-2.0-flash-lite)   ← FALLBACK — 1 500 req/jour gratuit
```
- **Pourquoi Groq en principal :** 14 400 req/jour vs 1 500 pour Gemini. Gratuit, ultra-rapide.
- **SDK Groq :** `groq>=1.1.0` — force le JSON natif via `response_format={"type": "json_object"}`
- **SDK Gemini :** `google-genai>=1.0.0` (⚠️ PAS `google-generativeai` — ancienne version v1beta)
- **⚠️ JAMAIS utiliser `google-generativeai`** : utilise l'endpoint v1beta → modèles Gemini 2.x non trouvés
- **⚠️ JAMAIS utiliser `gemini-1.5-flash`** : non disponible sur les nouvelles clés AI Studio (archivé)
- **Modèle Gemini correct :** `gemini-2.0-flash-lite` via `google.genai.Client(api_key=...)`

### 4. Cache IA (module-level uniquement)
- Les fonctions cachées sont **module-level** (`extraire_cv_cache`, `scorer_offre_cache`) et NON sur des méthodes d'instance
- **⚠️ NE JAMAIS mettre `@st.cache_data` sur une méthode de classe** : Streamlit sérialise l'instance → bug de modèle en cache
- Le cache est basé sur le hash du texte CV + texte offre + clés API

### 5. Gestion des Secrets
- **Local :** `.streamlit/secrets.toml` (ajouté au `.gitignore`)
- **Cloud :** Variables d'environnement via l'interface Streamlit Cloud
- **Jamais :** Clés en dur dans le code ou dans `session_state`
- **Clés nécessaires :** `GROQ_API_KEY` (principal) + `GEMINI_API_KEY` (fallback)

---

## 📦 STACK TECHNIQUE

| Composant | Technologie | Version minimale | Notes |
|---|---|---|---|
| Langage | Python | 3.13+ | |
| Interface | Streamlit | 1.35.0 | CSS sombre unifié |
| Scraping | Playwright | 1.44.0 | channel="chrome" |
| Anti-détection | rebrowser-patches | 0.1.0 | pip install depuis GitHub |
| Fallback HTTP | httpx + trafilatura | 0.27.0 / 1.9.0 | |
| **IA Principal** | **Groq (llama-3.3-70b)** | **groq 1.1.0** | **14 400 req/jour gratuit** |
| **IA Fallback** | **Google Gemini 2.0 Flash Lite** | **google-genai 1.0.0** | **SDK v1 — PAS google-generativeai** |
| Auth Google | google-auth-oauthlib | 1.2.0 | |
| PDF | fpdf2 | 2.7.9 | |
| Validation | Pydantic | 2.7.0 | |
| Retry | Tenacity | 8.3.0 | |
| Logging | Loguru | 0.7.2 | |

---

## 🌐 SOURCES CIBLES (Scraping)

| Plateforme | Méthode | Statut |
|---|---|---|
| **LinkedIn** | Playwright + rebrowser | ⚠️ Anti-bot fort — délais humains obligatoires |
| **Indeed** | Playwright + rebrowser | ⚠️ DataDome — rotation UA nécessaire |
| **France Travail** | API publique REST | ✅ Gratuite, pas de scraping |

---

## 🔄 FLUX UTILISATEUR (Workflow)

```
1. [SIDEBAR] Utilisateur configure : Clé Groq (principal) + Clé Gemini (fallback) + Upload CV PDF
2. [TAB SCAN] Saisit URL ou mots-clés → Lance le scraping → Affiche liste d'offres
3. [TAB ANALYSE] Sélectionne une offre → Calcul du score IA → Affiche gaps
4. [TAB GÉNÉRATION] Génère Lettre + CV adapté (PDF) → Prévisualisation
5. [TAB SUIVI] Enregistre dans Google Sheets + crée brouillon Gmail
6. [TAB GUIDE] Manuel d'utilisation intégré pour nouveaux utilisateurs
```

---

## 🚫 RÈGLES ABSOLUES (ne jamais enfreindre)

1. `AUCUNE` clé API en dur dans le code source
2. `TOUJOURS` utiliser Try/Except sur les appels réseau et IA
3. `TOUJOURS` commenter le code en français (jury BTS)
4. `JAMAIS` modifier le pipeline Extract→Score→Augment sans mettre à jour ce fichier
5. `TOUJOURS` valider les données avec Pydantic avant de les passer à l'IA
6. `JAMAIS` utiliser `google-generativeai` ou `gemini-1.5-flash` (dépréciés / non disponibles)
7. `JAMAIS` mettre `@st.cache_data` sur une méthode d'instance de classe
8. `TOUJOURS` utiliser `groq-genai` via `google.genai.Client(api_key=...)` pour Gemini

---

## ⚠️ PIÈGES CONNUS (bugs résolus — ne pas reproduire)

| Bug | Symptôme | Cause | Fix appliqué |
|---|---|---|---|
| Modèle Gemini en cache | `404 gemini-pro-vision` | `@st.cache_data` sur méthode d'instance | Cache module-level uniquement |
| SDK v1beta | `404 gemini-1.5-flash not found` | `google-generativeai` utilise v1beta | Migré vers `google-genai` (v1) |
| Modèle archivé | `404 gemini-1.5-flash` | Non disponible sur nouvelles clés | Remplacé par `gemini-2.0-flash-lite` |
| Rate limit Groq | `429 RESOURCE_EXHAUSTED` | >30 RPM sur clé unique | Retry tenacity + fallback Gemini |
| PDF scanné | Texte vide → crash Gemini | PDF image sans couche texte | Détection `< 50 chars` + message clair |
| HTML dans cards | `</p>` affiché brut | Injection HTML sans sanitisation | `html.escape()` + strip tags |

---

## 📊 ÉTAT D'AVANCEMENT

| Module | Statut | Notes |
|---|---|---|
| `requirements.txt` | ✅ Terminé | groq + google-genai |
| `AGENTS.md` | ✅ Terminé | Ce fichier — mis à jour 04/04/2026 |
| `app.py` | ✅ Terminé | UI dark unifiée, Guide intégré, sidebar dual-provider |
| `core/brain.py` | ✅ Terminé | Dual Provider Groq→Gemini, cache module-level safe |
| `core/scraper.py` | ✅ Terminé | Ghost + fallback httpx |
| `core/google_api.py` | ✅ Terminé | OAuth2 Sheets + Gmail |
| `core/pdf_engine.py` | ✅ Terminé | Génération PDF |
| `core/session_manager.py` | ✅ Terminé | État typé Streamlit |
| `assets/prompts/` | ✅ Terminé | 3 prompts versionnés |

---

## 🗓️ JOURNAL DES MODIFICATIONS

| Date | Agent | Action |
|---|---|---|
| 2026-04-03 | Antigravity | Initialisation complète du projet — Phase 1, 2, 3 |
| 2026-04-03 | Antigravity | CSS unifié sombre, correction bug HTML cards, ajout onglet Guide |
| 2026-04-04 | Antigravity | Migration SDK : `google-generativeai` → `google-genai` (fix 404 v1beta) |
| 2026-04-04 | Antigravity | Ajout dual provider : Groq (principal) + Gemini (fallback) |
| 2026-04-04 | Antigravity | Refactoring cache : `@st.cache_data` déplacé sur fonctions module-level |
| 2026-04-04 | Antigravity | Modèle Gemini : `gemini-1.5-flash` → `gemini-2.0-flash-lite` |
