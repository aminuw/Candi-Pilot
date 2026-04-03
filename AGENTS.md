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
| **Langue du code** | Python 3.12+ |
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
│   ├── brain.py                # GeminiBrain — Extract / Score / Rewrite
│   ├── google_api.py           # GoogleService — Sheets + Gmail OAuth2
│   ├── pdf_engine.py           # Génération PDF via fpdf2
│   └── session_manager.py     # SessionManager — État Streamlit typé
└── assets/
    └── prompts/                # Prompts Gemini versionnés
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
CV_PDF → [Gemini: extract_cv.txt] → fact_list (JSON) ← SOURCE DE VÉRITÉ IMMUABLE
fact_list + job_text → [Gemini: score_job.txt] → score (0-100) + gap_list
fact_list + gap_list → [Gemini: rewrite_doc.txt] → lettre/cv adapté
```
- **Contrainte absolue :** Le prompt `rewrite_doc.txt` contient : *"Tu ne peux JAMAIS inventer une compétence absente de {fact_list}"*
- **Validation finale :** Un appel Gemini supplémentaire vérifie l'absence d'hallucination

### 3. Gestion des Secrets
- **Local :** `.streamlit/secrets.toml` (ajouté au `.gitignore`)
- **Cloud :** Variables d'environnement via l'interface Streamlit Cloud
- **Jamais :** Clés en dur dans le code ou dans `session_state`

### 4. Cache IA
- Les appels Gemini sont décorés `@st.cache_data(ttl=3600)` pour éviter les doublons
- Le cache est basé sur le hash du texte CV + texte offre

---

## 📦 STACK TECHNIQUE

| Composant | Technologie | Version minimale |
|---|---|---|
| Langage | Python | 3.12+ |
| Interface | Streamlit | 1.35.0 |
| Scraping | Playwright | 1.44.0 |
| Anti-détection | rebrowser-patches | 0.1.0 |
| Fallback HTTP | httpx + trafilatura | 0.27.0 / 1.9.0 |
| IA | Google Gemini 1.5 Flash | via google-generativeai 0.7.0 |
| Auth Google | google-auth-oauthlib | 1.2.0 |
| PDF | fpdf2 | 2.7.9 |
| Validation | Pydantic | 2.7.0 |
| Retry | Tenacity | 8.3.0 |
| Logging | Loguru | 0.7.2 |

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
1. [SIDEBAR] Utilisateur configure : Clé Gemini, Upload CV PDF
2. [TAB SCAN] Saisit URL ou mots-clés → Lance le scraping → Affiche liste d'offres
3. [TAB ANALYSE] Sélectionne une offre → Calcul du score IA → Affiche gaps
4. [TAB GÉNÉRATION] Génère Lettre + CV adapté (PDF) → Prévisualisation
5. [TAB SUIVI] Enregistre dans Google Sheets + crée brouillon Gmail
```

---

## 🚫 RÈGLES ABSOLUES (ne jamais enfreindre)

1. `AUCUNE` clé API en dur dans le code source
2. `TOUJOURS` utiliser Try/Except sur les appels réseau et IA
3. `TOUJOURS` commenter le code en français (jury BTS)
4. `JAMAIS` modifier le pipeline Extract→Score→Augment sans mettre à jour ce fichier
5. `TOUJOURS` valider les données avec Pydantic avant de les passer à Gemini

---

## 📊 ÉTAT D'AVANCEMENT

| Module | Statut | Notes |
|---|---|---|
| `requirements.txt` | ✅ Terminé | |
| `AGENTS.md` | ✅ Terminé | Ce fichier |
| `app.py` | ✅ Terminé | UI Streamlit complète |
| `core/brain.py` | ✅ Terminé | Pipeline Gemini complet |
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
