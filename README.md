# 🚀 Candi-Pilot

> **Automatisation intelligente de la recherche d'emploi — BTS SIO SLAM 2026**

Auto-afrit scanne les offres d'emploi (France Travail, Adzuna, LinkedIn), analyse votre compatibilité avec votre CV via l'IA (Groq/Gemini), génère une lettre de motivation et un CV adaptés, puis synchronise tout dans Google Sheets et Gmail — en quelques clics.

---

## ✨ Fonctionnalités

| Onglet | Description |
|--------|-------------|
| 🔍 **Scan Offres** | Scraping intelligent (France Travail, Adzuna, LinkedIn) avec déduplication automatique |
| 🧠 **Analyse IA** | Score de compatibilité 0-100, gaps de compétences, recommandation personnalisée |
| ✍️ **Génération** | Lettre de motivation + CV adapté au poste en PDF |
| 📊 **Suivi** | Enregistrement Google Sheets + brouillon Gmail avec pièces jointes |
| 📖 **Guide** | Documentation intégrée |

---

## ⚡ Installation rapide

### Prérequis
- Python 3.13+
- pip

### 1. Cloner le projet
```bash
git clone https://github.com/VOTRE_USERNAME/auto-afrit.git
cd auto-afrit
```

### 2. Installer les dépendances
```bash
pip install -r requirements.txt
```

### 3. Configurer les clés API

Copiez le fichier exemple et remplissez vos clés :
```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Puis éditez `.streamlit/secrets.toml` avec vos clés (voir section **Configuration** ci-dessous).

### 4. Lancer l'application
```bash
streamlit run app.py
```

L'application s'ouvre automatiquement sur `http://localhost:8502`

---

## 🔑 Configuration

### Clés obligatoires (au moins une)

#### Groq — RECOMMANDÉ (14 400 req/jour gratuit, sans carte bancaire)
1. Allez sur → **https://console.groq.com**
2. Créez un compte gratuit
3. **API Keys** > **Create API Key**
4. Copiez la clé dans `secrets.toml` :
   ```toml
   GROQ_API_KEY = "gsk_..."
   ```

#### Google Gemini — Fallback (1 500 req/jour gratuit)
1. Allez sur → **https://aistudio.google.com/app/apikey**
2. Connectez-vous avec votre compte Google
3. **Create API Key**
4. Copiez la clé :
   ```toml
   GEMINI_API_KEY = "AIzaSy..."
   ```

---

### Sources d'offres (optionnelles mais recommandées)

#### France Travail (ex Pôle Emploi) — GRATUIT, illimité
1. Allez sur → **https://francetravail.io/**
2. Créez un compte > **Mes Applications** > **Créer**
3. Activez le service **"Offres d'emploi v2"**
4. Copiez **Client ID** et **Client Secret** :
   ```toml
   FRANCE_TRAVAIL_CLIENT_ID     = "PAR_..."
   FRANCE_TRAVAIL_CLIENT_SECRET = "abc123..."
   ```

#### Adzuna — 250 req/mois gratuit
1. Allez sur → **https://developer.adzuna.com/**
2. Register > **Create App**
3. Copiez **App ID** et **App Key** :
   ```toml
   ADZUNA_APP_ID  = "..."
   ADZUNA_APP_KEY = "..."
   ```

---

### Google Sheets + Gmail (optionnel)

Permet d'enregistrer vos candidatures dans un tableur et de créer des brouillons d'e-mail automatiquement.

#### Étape 1 — Créer un projet Google Cloud
1. Allez sur → **https://console.cloud.google.com/**
2. **Nouveau projet** > donnez-lui un nom (ex: `auto-afrit`)
3. **APIs & Services** > **Bibliothèque** > Activez :
   - `Gmail API`
   - `Google Sheets API`

#### Étape 2 — Créer les credentials OAuth2
1. **APIs & Services** > **Identifiants** > **Créer des identifiants** > **ID client OAuth**
2. Type : **Application de bureau** *(Desktop app)*
3. Téléchargez le fichier JSON > renommez-le **`credentials.json`**
4. Placez-le à la racine du projet (`auto-afrit/credentials.json`)

#### Étape 3 — Générer le refresh_token
```bash
python generer_token.py
```
Un navigateur s'ouvre → connectez-vous avec votre compte Google → autorisez l'accès.

Le terminal affiche les valeurs à coller dans `secrets.toml` :
```toml
[google_oauth]
type          = "authorized_user"
client_id     = "..."
client_secret = "..."
refresh_token = "..."
```

---

## 📁 Structure du projet

```
auto-afrit/
├── app.py                          # Point d'entrée Streamlit
├── requirements.txt                # Dépendances Python
├── generer_token.py                # Utilitaire OAuth2 Google
├── AGENTS.md                       # Documentation technique du projet
├── .streamlit/
│   ├── secrets.toml                # ⚠️ VOS clés API (jamais commité)
│   └── secrets.toml.example        # ✅ Template vide à copier
├── core/
│   ├── brain.py                    # IA — Groq + Gemini dual provider
│   ├── scraper.py                  # Scraping des offres
│   ├── google_api.py               # Sheets + Gmail OAuth2
│   ├── pdf_engine.py               # Génération PDF
│   ├── session_manager.py          # Gestion de l'état Streamlit
│   └── storage.py                  # Déduplication des offres vues
└── assets/
    └── prompts/
        ├── extract_cv.txt          # Prompt extraction CV
        ├── score_job.txt           # Prompt scoring offre
        └── rewrite_doc.txt         # Prompt réécriture lettre/CV
```

---

## ☁️ Déploiement sur Streamlit Cloud (gratuit)

1. **Pusher** le dépôt sur GitHub *(sans `secrets.toml` — il est dans `.gitignore`)*
2. Allez sur → **https://share.streamlit.io/**
3. **New app** > sélectionnez votre dépôt > `app.py`
4. **Advanced settings** > **Secrets** > Collez le contenu de votre `secrets.toml`
5. **Deploy** → l'app est accessible via une URL publique

---

## ⚠️ Sécurité

| Fichier | Commité ? | Raison |
|---------|-----------|--------|
| `.streamlit/secrets.toml` | ❌ Non | Contient toutes les clés API |
| `credentials.json` | ❌ Non | Credentials OAuth Google |
| `token_backup.json` | ❌ Non | Refresh token OAuth |
| `data/` | ❌ Non | Données personnelles (offres vues) |
| `.streamlit/secrets.toml.example` | ✅ Oui | Template vide, sans données sensibles |

> **Ne partagez jamais votre `secrets.toml` !** Chaque utilisateur génère ses propres clés gratuitement.

---

## 🐛 Problèmes fréquents

| Erreur | Cause | Solution |
|--------|-------|----------|
| `404 gemini-1.5-flash` | Modèle archivé | Utiliser `gemini-2.0-flash-lite` (déjà configuré) |
| `429 RESOURCE_EXHAUSTED` | Quota Gemini atteint | Configurer une clé **Groq** (principal) |
| `invalid_scope` | Scopes OAuth désynchronisés | Relancer `python generer_token.py` |
| PDF scanné non lisible | PDF image sans texte | Exporter depuis Word/LibreOffice/Canva |
| `Unable to parse range` | Onglet Sheets absent | L'app le crée automatiquement au 1er clic |

---

## 🧑‍💻 Technologies utilisées

- **Streamlit** — Interface web
- **Groq (llama-3.3-70b)** — IA principale (gratuit)
- **Google Gemini 2.0 Flash Lite** — IA fallback (gratuit)
- **Playwright** — Scraping LinkedIn
- **fpdf2** — Génération PDF
- **Google Sheets API + Gmail API** — Synchronisation

---

## 📄 Licence

Projet académique — BTS SIO SLAM — Orléans, France — 2026.
