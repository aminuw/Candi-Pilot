"""
AUTO-AFRIT — Interface Streamlit principale
==========================================
Point d'entrée de l'application. Orchestre tous les modules :
  - Sidebar : configuration (clé API, upload CV, paramètres Google)
  - Tab SCAN : recherche et scraping d'offres d'emploi
  - Tab ANALYSE : scoring IA et visualisation des gaps
  - Tab GÉNÉRATION : production de la lettre + CV PDF
  - Tab SUIVI : synchronisation Google Sheets + brouillon Gmail

Lancement : streamlit run app.py

BTS SIO SLAM — Orléans, France — 2026
"""

import html as _html
import streamlit as st
from loguru import logger

# Modules internes auto-afrit
from core.session_manager import SessionManager, OffreEmploi
from core.brain import GeminiBrain, calculate_match
from core.scraper import rechercher_sync, scraper_sync
from core.google_api import GoogleService
from core.pdf_engine import (
    generer_lettre_pdf,
    generer_cv_pdf,
    extraire_texte_pdf,
)

# ==============================================================================
# Configuration de la page Streamlit
# ==============================================================================
st.set_page_config(
    page_title="Auto-Afrit — Automatisation Candidatures",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com/votre-repo/auto-afrit",
        "About":    "Auto-Afrit — BTS SIO SLAM 2026 — Outil d'automatisation de candidatures",
    },
)

# ==============================================================================
# CSS personnalisé — Design professionnel sombre
# ==============================================================================
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    :root {
        --primary:    #3B82F6;
        --primary-dk: #1E40AF;
        --bg-dark:    #0F172A;
        --bg-main:    #111827;
        --bg-card:    #1E293B;
        --bg-input:   #1E293B;
        --bg-hover:   #263548;
        --text-main:  #F1F5F9;
        --text-muted: #94A3B8;
        --text-sub:   #CBD5E1;
        --success:    #22C55E;
        --warning:    #F59E0B;
        --danger:     #EF4444;
        --border:     #2D3F55;
        --radius:     12px;
    }

    /* === BASE === */
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif !important;
    }
    /* Fond sombre uniforme sur tout le contenu principal */
    .main, .block-container, [data-testid="stAppViewContainer"],
    [data-testid="stVerticalBlock"] {
        background-color: var(--bg-main) !important;
        color: var(--text-main) !important;
    }
    .block-container { padding: 1.5rem 2rem 3rem !important; max-width: 1400px; }
    section[data-testid="stSidebar"] + div { background: var(--bg-main) !important; }

    /* === SIDEBAR === */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0A1628 0%, #0F1E38 100%) !important;
        border-right: 1px solid var(--border) !important;
    }
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span { color: var(--text-sub) !important; }
    [data-testid="stSidebar"] h3 { color: var(--primary) !important; font-size: 0.85rem !important;
        text-transform: uppercase; letter-spacing: 0.05em; }
    /* Upload widget dans la sidebar — fond sombre */
    [data-testid="stSidebar"] [data-testid="stFileUploader"] {
        background: var(--bg-card) !important;
        border: 1px dashed var(--border) !important;
        border-radius: 8px !important;
    }
    [data-testid="stSidebar"] [data-testid="stFileUploader"] *,
    [data-testid="stSidebar"] [data-testid="stFileUploader"] button {
        background: transparent !important;
        color: var(--text-muted) !important;
        border: none !important;
    }

    /* === TYPOGRAPHIE === */
    h1 { color: var(--text-main) !important; font-weight: 700 !important; font-size: 1.9rem !important; }
    h2 { color: var(--primary) !important; font-weight: 600 !important; font-size: 1.35rem !important;
         border-bottom: 1px solid var(--border); padding-bottom: 0.4rem; margin-bottom: 1rem !important; }
    h3 { color: var(--text-main) !important; font-weight: 600 !important; font-size: 1.05rem !important; }
    p, li { color: var(--text-sub) !important; }
    label { color: var(--text-muted) !important; font-size: 0.82rem !important; font-weight: 500 !important;
            text-transform: uppercase; letter-spacing: 0.04em; }

    /* === CARDS === */
    .afrit-card {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 1.1rem 1.4rem;
        margin: 0.6rem 0;
        transition: border-color 0.2s, background 0.2s;
    }
    .afrit-card:hover { border-color: var(--primary); background: var(--bg-hover); }

    /* Card étape du guide */
    .guide-step {
        display: flex; gap: 1rem; align-items: flex-start;
        background: var(--bg-card); border: 1px solid var(--border);
        border-radius: var(--radius); padding: 1.1rem 1.4rem; margin: 0.5rem 0;
        transition: border-color 0.2s;
    }
    .guide-step:hover { border-color: var(--primary); }
    .guide-step-num {
        min-width: 36px; height: 36px; border-radius: 50%;
        background: linear-gradient(135deg, var(--primary), var(--primary-dk));
        color: white; font-weight: 700; font-size: 1rem;
        display: flex; align-items: center; justify-content: center;
    }
    .guide-badge {
        display: inline-block; padding: 0.2rem 0.6rem; border-radius: 20px;
        font-size: 0.72rem; font-weight: 600; letter-spacing: 0.04em;
        margin-bottom: 0.3rem;
    }
    .badge-required { background: rgba(239,68,68,0.15); color: #FCA5A5; border: 1px solid rgba(239,68,68,0.3); }
    .badge-optional { background: rgba(100,116,139,0.2); color: #94A3B8; border: 1px solid rgba(100,116,139,0.3); }
    .badge-tip      { background: rgba(59,130,246,0.15); color: #93C5FD; border: 1px solid rgba(59,130,246,0.3); }

    /* === SCORE BADGES === */
    .score-badge {
        display: inline-flex; align-items: center; justify-content: center;
        width: 72px; height: 72px; border-radius: 50%;
        font-size: 1.5rem; font-weight: 700; color: white; margin: 0.5rem;
        box-shadow: 0 4px 16px rgba(0,0,0,0.4);
    }
    .score-high   { background: linear-gradient(135deg, #22C55E, #16A34A); }
    .score-medium { background: linear-gradient(135deg, #F59E0B, #D97706); }
    .score-low    { background: linear-gradient(135deg, #EF4444, #DC2626); }

    /* === BOUTONS === */
    .stButton > button {
        background: linear-gradient(135deg, var(--primary), var(--primary-dk)) !important;
        color: white !important; border: none !important; border-radius: 8px !important;
        font-weight: 600 !important; font-size: 0.88rem !important;
        padding: 0.55rem 1.4rem !important;
        transition: opacity 0.2s, transform 0.15s, box-shadow 0.2s !important;
        box-shadow: 0 2px 8px rgba(59,130,246,0.3) !important;
    }
    .stButton > button:hover {
        opacity: 0.92 !important; transform: translateY(-2px) !important;
        box-shadow: 0 6px 18px rgba(59,130,246,0.45) !important;
    }
    /* Bouton reset (destructif) — couleur neutre */
    .stButton > button[kind="secondary"] {
        background: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        box-shadow: none !important;
    }

    /* === INPUTS === */
    .stTextInput > div > div > input,
    .stTextArea textarea {
        background-color: var(--bg-card) !important;
        color: var(--text-main) !important;
        border: 1px solid var(--border) !important;
        border-radius: 8px !important;
        font-family: 'Inter', sans-serif !important;
    }
    .stTextInput > div > div > input:focus,
    .stTextArea textarea:focus {
        border-color: var(--primary) !important;
        box-shadow: 0 0 0 2px rgba(59,130,246,0.2) !important;
    }
    /* Selectbox */
    [data-baseweb="select"] > div {
        background-color: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-radius: 8px !important;
        color: var(--text-main) !important;
    }
    /* Radio buttons */
    .stRadio > div { gap: 0.5rem !important; }
    .stRadio label { color: var(--text-sub) !important;
        text-transform: none !important; letter-spacing: 0 !important; }

    /* === MÉTRIQUES === */
    [data-testid="stMetric"] {
        background: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius) !important;
        padding: 1rem 1.25rem !important;
    }
    [data-testid="stMetricLabel"] { color: var(--text-muted) !important; font-size: 0.78rem !important; }
    [data-testid="stMetricValue"] { color: var(--text-main) !important; font-weight: 700 !important; }

    /* === ONGLETS === */
    .stTabs [data-baseweb="tab-list"] {
        gap: 3px; background: var(--bg-card);
        border-radius: var(--radius); padding: 4px;
        border: 1px solid var(--border);
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px !important;
        color: var(--text-muted) !important;
        font-weight: 500 !important; font-size: 0.88rem !important;
        padding: 0.45rem 1rem !important;
        transition: color 0.2s !important;
    }
    .stTabs [data-baseweb="tab"]:hover { color: var(--text-main) !important; }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, var(--primary), var(--primary-dk)) !important;
        color: white !important;
        box-shadow: 0 2px 8px rgba(59,130,246,0.35) !important;
    }
    /* Contenu des onglets — fond sombre */
    .stTabs [data-baseweb="tab-panel"] {
        background: var(--bg-main) !important;
        padding-top: 1.2rem !important;
    }

    /* === PROGRESS & SPINNER === */
    .stProgress > div > div > div { background: var(--primary) !important; border-radius: 4px !important; }
    .stProgress > div > div { background: var(--bg-card) !important; border-radius: 4px !important; }
    .stSpinner > div { border-top-color: var(--primary) !important; }

    /* === ALERTES === */
    [data-testid="stAlert"] {
        border-radius: 8px !important;
        border: 1px solid !important;
    }
    [data-testid="stAlert"][data-baseweb="notification"] {
        background: rgba(34,197,94,0.08) !important;
        border-color: rgba(34,197,94,0.4) !important;
    }

    /* === SEPARATEUR === */
    hr { border-color: var(--border) !important; margin: 1.2rem 0 !important; }

    /* === EXPANDER === */
    [data-testid="stExpander"] {
        background: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius) !important;
    }
    [data-testid="stExpander"] summary { color: var(--text-sub) !important; }

    /* === DATAFRAME === */
    [data-testid="stDataFrame"] {
        background: var(--bg-card) !important;
        border-radius: var(--radius) !important;
        border: 1px solid var(--border) !important;
    }

    /* === LINK BUTTON === */
    a[data-testid="stLinkButton"] button {
        background: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        color: var(--text-sub) !important;
        box-shadow: none !important;
    }
    a[data-testid="stLinkButton"] button:hover {
        border-color: var(--primary) !important; color: var(--primary) !important;
        transform: translateY(-1px) !important;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# Initialisation de la session (une seule fois au démarrage)
# ==============================================================================
SessionManager.initialiser()

# ==============================================================================
# SIDEBAR — Configuration globale
# ==============================================================================
with st.sidebar:
    # Logo + Titre
    st.markdown("""
    <div style="text-align:center; padding: 1rem 0 0.5rem;">
        <div style="font-size:3rem;">🚀</div>
        <h1 style="font-size:1.6rem; color:#3B82F6; margin:0.2rem 0;">Auto-Afrit</h1>
        <p style="color:#64748B; font-size:0.8rem; margin:0;">Automatisation Candidatures — BTS SIO 2026</p>
    </div>
    """, unsafe_allow_html=True)
    st.divider()

    # --- Section : Clé API Gemini ---
    st.markdown("### 🔑 Configuration IA")
    gemini_key = st.text_input(
        "Clé API Google Gemini",
        type="password",
        value=st.secrets.get("GEMINI_API_KEY", ""),
        placeholder="AIza...",
        help="Obtenez votre clé gratuite sur https://aistudio.google.com",
        key="input_gemini_key",
    )

    # Indicateur de statut de la clé
    if gemini_key:
        st.success("✓ Clé API configurée", icon="✅")
    else:
        st.warning("Clé API requise pour l'analyse IA", icon="⚠️")

    st.divider()

    # --- Section : Upload du CV ---
    st.markdown("### 📄 Votre CV Source")
    fichier_cv = st.file_uploader(
        "Uploadez votre CV (PDF)",
        type=["pdf"],
        help="Ce CV est la source de vérité — l'IA n'inventera rien en dehors de son contenu.",
        key="uploader_cv",
    )

    if fichier_cv is not None:
        # Stockage des bytes du PDF en session
        cv_bytes = fichier_cv.read()
        SessionManager.set_cv_pdf_bytes(cv_bytes)

        # Extraction du texte si pas encore fait
        if SessionManager.get_cv_donnees() is None:
            with st.spinner("Lecture du CV en cours..."):
                texte_cv = extraire_texte_pdf(cv_bytes)
                if texte_cv and gemini_key:
                    try:
                        # Extraction des faits via Gemini (Étape 1 du pipeline)
                        cerveau = GeminiBrain(api_key=gemini_key)
                        donnees_cv = cerveau.extraire_cv(texte_cv)
                        from core.session_manager import DonneesCV
                        donnees_session = DonneesCV(
                            competences=donnees_cv.competences,
                            experiences=[dict(e) for e in donnees_cv.experiences],
                            formations=[dict(f) for f in donnees_cv.formations],
                            langues=donnees_cv.langues,
                            resume_brut=texte_cv,
                        )
                        SessionManager.set_cv_donnees(donnees_session)
                        logger.success("CV analysé et faits extraits.")
                    except Exception as e:
                        st.error(f"Erreur extraction CV : {e}")
                elif not gemini_key:
                    st.info("Configurez votre clé Gemini pour analyser le CV.")

        # Affichage des données extraites
        cv_data = SessionManager.get_cv_donnees()
        if cv_data:
            st.success(f"✓ CV analysé — {len(cv_data.competences)} compétences détectées", icon="📊")
            with st.expander("Voir les compétences extraites"):
                for comp in cv_data.competences[:8]:
                    st.markdown(f"• {comp}")
                if len(cv_data.competences) > 8:
                    st.caption(f"+ {len(cv_data.competences) - 8} autres...")

    st.divider()

    # --- Section : Informations candidat ---
    st.markdown("### 👤 Vos Coordonnées")
    nom_candidat  = st.text_input("Nom complet", placeholder="Marie Dupont", key="nom_candidat")
    email_cand    = st.text_input("Email",        placeholder="marie.dupont@email.com", key="email_cand")
    tel_cand      = st.text_input("Téléphone",    placeholder="+33 6 12 34 56 78", key="tel_cand")

    st.divider()

    # --- Section : Google (optionnel) ---
    st.markdown("### 🔗 Google Sync (optionnel)")
    sheets_id = st.text_input(
        "ID Google Sheets",
        placeholder="1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms",
        help="L'ID se trouve dans l'URL de votre feuille Google Sheets",
        key="sheets_id",
    )

    btn_auth_google = st.button("🔐 Connecter Google", use_container_width=True, key="btn_google_auth")
    if btn_auth_google:
        with st.spinner("Authentification Google..."):
            service = GoogleService()
            if service.authentifier():
                SessionManager.set_google_auth(True)
                st.session_state["_google_service"] = service
                st.success("✓ Connected to Google!", icon="✅")
            else:
                st.error("Échec de l'authentification. Vérifiez secrets.toml")

    if SessionManager.is_google_auth():
        st.success("✓ Google connecté", icon="🟢")

    st.divider()

    # Bouton reset
    if st.button("🗑️ Réinitialiser la session", use_container_width=True, key="btn_reset"):
        SessionManager.reset_complet()
        st.rerun()


# ==============================================================================
# CONTENU PRINCIPAL — Onglets
# ==============================================================================

# En-tête principal
st.markdown("""
<div style="margin-bottom: 1.5rem;">
    <h1>🚀 Auto-Afrit</h1>
    <p style="color:#64748B; font-size:1rem; margin-top:-0.5rem;">
        Trouvez, analysez et postulez aux meilleures offres en quelques clics — propulsé par Gemini AI
    </p>
</div>
""", unsafe_allow_html=True)

# Métriques rapides en haut
col_m1, col_m2, col_m3, col_m4 = st.columns(4)
offres_session = SessionManager.get_offres()
with col_m1:
    st.metric("📋 Offres scrapées",    len(offres_session))
with col_m2:
    offres_analysees = [o for o in offres_session if o.score is not None]
    st.metric("🧠 Offres analysées",   len(offres_analysees))
with col_m3:
    score_moy = (
        sum(o.score for o in offres_analysees) // len(offres_analysees)
        if offres_analysees else 0
    )
    st.metric("📈 Score moyen",        f"{score_moy}/100")
with col_m4:
    candidatures = [o for o in offres_session if o.statut == "candidaté"]
    st.metric("✉️ Candidatures",       len(candidatures))

st.divider()

# --- Onglets principaux ---
tab_scan, tab_analyse, tab_generation, tab_suivi, tab_guide = st.tabs(
    ["🔍 Scan Offres", "🧠 Analyse IA", "✍️ Génération", "📊 Suivi", "📖 Guide"]
)


# ==============================================================================
# TAB 1 : SCAN — Recherche et scraping d'offres
# ==============================================================================
with tab_scan:
    st.markdown("## 🔍 Scanner des Offres d'Emploi")
    st.caption("Recherchez par mots-clés ou collez directement l'URL d'une offre.")

    # Mode de recherche
    mode = st.radio(
        "Mode de recherche",
        ["🔎 Mots-clés (multi-sources)", "🔗 URL directe d'une offre"],
        horizontal=True,
        key="mode_scan",
    )

    if mode == "🔎 Mots-clés (multi-sources)":
        col_s1, col_s2, col_s3 = st.columns([3, 2, 1])
        with col_s1:
            mots_cles = st.text_input(
                "Mots-clés de recherche",
                placeholder="Développeur Python, Data Engineer, etc.",
                key="mots_cles",
            )
        with col_s2:
            localisation = st.text_input(
                "Localisation",
                value="Orléans",
                placeholder="Paris, Lyon, 45000...",
                key="localisation",
            )
        with col_s3:
            source = st.selectbox(
                "Source",
                ["france_travail", "linkedin", "indeed"],
                format_func=lambda x: {
                    "france_travail": "🇫🇷 France Travail",
                    "linkedin": "💼 LinkedIn",
                    "indeed": "🔵 Indeed",
                }[x],
                key="source_scan",
            )

        btn_scan = st.button(
            "🚀 Lancer la recherche",
            use_container_width=True,
            type="primary",
            key="btn_scan_keywords",
            disabled=not mots_cles,
        )

        if btn_scan and mots_cles:
            avec_barre = st.progress(0, text="Initialisation du scraper...")
            try:
                avec_barre.progress(20, text=f"Connexion à {source}...")
                resultats = rechercher_sync(mots_cles, localisation, source)
                avec_barre.progress(80, text="Traitement des résultats...")

                if resultats:
                    nouvelles_offres = []
                    for r in resultats:
                        offre = OffreEmploi(
                            titre=r.get("titre", "Offre sans titre"),
                            entreprise=r.get("entreprise", "Entreprise inconnue"),
                            localisation=r.get("localisation", localisation),
                            description=r.get("description_courte", r.get("texte_brut", "")[:500]),
                            url=r.get("url", ""),
                            source=r.get("source", source),
                        )
                        nouvelles_offres.append(offre)
                    SessionManager.set_offres(nouvelles_offres)
                    avec_barre.progress(100, text="Terminé !")
                    st.success(f"✅ {len(nouvelles_offres)} offres trouvées !", icon="🎯")
                else:
                    avec_barre.empty()
                    st.warning("Aucune offre trouvée. Essayez d'autres mots-clés.", icon="🔍")
            except Exception as e:
                avec_barre.empty()
                st.error(f"Erreur lors du scan : {e}", icon="❌")

    else:  # Mode URL directe
        url_offre = st.text_input(
            "URL de l'offre d'emploi",
            placeholder="https://www.linkedin.com/jobs/view/...",
            key="url_directe",
        )

        btn_scan_url = st.button(
            "📥 Extraire l'offre",
            use_container_width=True,
            type="primary",
            key="btn_scan_url",
            disabled=not url_offre,
        )

        if btn_scan_url and url_offre:
            with st.spinner("Scraping en cours (mode furtif)..."):
                try:
                    texte = scraper_sync(url_offre)
                    if texte:
                        offre = OffreEmploi(
                            titre="Offre scrapée",
                            entreprise="À préciser",
                            description=texte[:2000],
                            url=url_offre,
                            source="URL directe",
                        )
                        offres_actuelles = SessionManager.get_offres()
                        offres_actuelles.append(offre)
                        SessionManager.set_offres(offres_actuelles)
                        st.success(f"✅ Offre extraite ({len(texte)} caractères) !", icon="🎯")
                        st.text_area("Aperçu du contenu extrait", texte[:500] + "...", height=150)
                    else:
                        st.error("Impossible d'extraire le contenu. Essayez avec une URL différente.")
                except Exception as e:
                    st.error(f"Erreur scraping : {e}")

    # --- Affichage des offres scrapées ---
    offres_actuelles = SessionManager.get_offres()
    if offres_actuelles:
        st.divider()
        st.markdown(f"### 📋 {len(offres_actuelles)} offre(s) dans votre pipeline")

        for idx, offre in enumerate(offres_actuelles):
            # Couleur du badge de score
            score_class = "score-high" if (offre.score or 0) >= 70 \
                else "score-medium" if (offre.score or 0) >= 40 else "score-low"

            with st.container():
                # Sanitisation du texte pour éviter l'injection HTML dans les cards
                titre_safe = _html.escape(offre.titre)
                entreprise_safe = _html.escape(offre.entreprise)
                loc_safe = _html.escape(offre.localisation)
                src_safe = _html.escape(offre.source)
                desc_brute = offre.description.replace('<', ' ').replace('>', ' ')
                desc_safe = desc_brute[:200] + ('...' if len(desc_brute) > 200 else '')

                score_html = (
                    f'<div class="score-badge {score_class}">{offre.score}</div>'
                    if offre.score is not None
                    else '<span style="color:#64748B; font-size:0.82rem; background:#1a2744; padding:0.3rem 0.7rem; border-radius:6px;">Non analysé</span>'
                )
                st.markdown(f"""
                <div class="afrit-card">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:1rem;">
                        <div style="flex:1; min-width:0;">
                            <div style="font-size:1rem; font-weight:600; color:#F1F5F9; margin-bottom:0.2rem;">{titre_safe}</div>
                            <div>
                                <span style="color:#3B82F6; font-weight:500;">{entreprise_safe}</span>
                                <span style="color:#64748B; font-size:0.82rem;"> &bull; {loc_safe} &bull; {src_safe}</span>
                            </div>
                            <div style="color:#94A3B8; font-size:0.85rem; margin-top:0.5rem; line-height:1.5;">{desc_safe}</div>
                        </div>
                        <div style="flex-shrink:0;">{score_html}</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                col_a, col_b, col_c = st.columns([2, 2, 1])
                with col_a:
                    if st.button(
                        f"🧠 Analyser cette offre",
                        key=f"btn_analyser_{idx}",
                        use_container_width=True,
                    ):
                        SessionManager.set_offre_active(offre)
                        st.success(f"Offre sélectionnée → allez dans l'onglet **🧠 Analyse IA**")
                with col_b:
                    if offre.url:
                        st.link_button("🔗 Voir l'offre originale", offre.url, use_container_width=True)
                with col_c:
                    statut_color = {"nouveau": "🔵", "analysé": "🟡", "candidaté": "🟢", "archivé": "⚫"}
                    st.caption(f"{statut_color.get(offre.statut, '⚪')} {offre.statut.capitalize()}")


# ==============================================================================
# TAB 2 : ANALYSE IA — Scoring et gaps
# ==============================================================================
with tab_analyse:
    st.markdown("## 🧠 Analyse IA de Compatibilité")

    offre_active = SessionManager.get_offre_active()
    cv_donnees   = SessionManager.get_cv_donnees()

    if not gemini_key:
        st.error("⚠️ Configurez votre clé API Gemini dans la sidebar pour utiliser l'analyse IA.")

    elif not cv_donnees:
        st.warning("📄 Uploadez votre CV dans la sidebar pour commencer l'analyse.")

    elif not offre_active:
        st.info("🔍 Sélectionnez une offre dans l'onglet **Scan Offres** pour la scorer.")

    else:
        # Affichage de l'offre sélectionnée
        st.markdown(f"""
        <div class="afrit-card">
            <h3 style="color:#3B82F6; margin:0 0 0.25rem 0;">{offre_active.titre}</h3>
            <p style="color:#94A3B8; margin:0;">{offre_active.entreprise} • {offre_active.localisation}</p>
        </div>
        """, unsafe_allow_html=True)

        col_an1, col_an2 = st.columns([1, 1])

        # Bouton de lancement de l'analyse
        with col_an1:
            btn_analyser = st.button(
                "🚀 Lancer l'analyse IA",
                type="primary",
                use_container_width=True,
                key="btn_lancer_analyse",
            )

        with col_an2:
            if offre_active.score is not None:
                st.success(f"✓ Analysé — Score : {offre_active.score}/100")

        if btn_analyser:
            # Lancement du pipeline Extract → Score
            barre_analyse = st.progress(0, "Initialisation de Gemini...")
            try:
                barre_analyse.progress(15, "Lecture des faits CV...")
                texte_cv_brut = cv_donnees.resume_brut
                description_offre = offre_active.description

                # Si la description est trop courte et qu'une URL existe, on scrape
                if len(description_offre) < 300 and offre_active.url:
                    barre_analyse.progress(30, "Scraping de l'offre complète...")
                    description_offre = scraper_sync(offre_active.url) or description_offre

                barre_analyse.progress(50, "Calcul du score IA (Gemini)...")
                resultat = calculate_match(texte_cv_brut, description_offre, gemini_key)

                barre_analyse.progress(85, "Enregistrement des résultats...")

                # Mise à jour de l'offre dans la session
                offre_active.score = resultat["score"]
                offre_active.gaps  = resultat["gaps"]
                offre_active.statut = "analysé"

                # Mise à jour dans la liste complète
                toutes_offres = SessionManager.get_offres()
                for i, o in enumerate(toutes_offres):
                    if o.url == offre_active.url:
                        toutes_offres[i] = offre_active
                        break
                SessionManager.set_offres(toutes_offres)
                SessionManager.set_offre_active(offre_active)

                # Sauvegarde en session pour l'onglet génération
                st.session_state["_derniere_analyse"] = resultat

                barre_analyse.progress(100, "Analyse terminée !")
                st.rerun()

            except Exception as e:
                barre_analyse.empty()
                st.error(f"Erreur lors de l'analyse : {e}", icon="❌")

        # --- Affichage des résultats (si déjà analysé) ---
        if offre_active.score is not None:
            score = offre_active.score
            analyse = st.session_state.get("_derniere_analyse", {})

            # Score visuel
            score_class = "score-high" if score >= 70 else "score-medium" if score >= 40 else "score-low"
            score_label = "Excellent match" if score >= 85 else \
                          "Bon match" if score >= 70 else \
                          "Match correct" if score >= 51 else \
                          "Match faible"

            st.markdown(f"""
            <div style="display:flex; align-items:center; gap:1.5rem; margin:1rem 0; padding:1.5rem;
                        background:#1E293B; border-radius:16px; border:1px solid #334155;">
                <div class="score-badge {score_class}" style="min-width:80px; min-height:80px; font-size:1.75rem;">
                    {score}
                </div>
                <div>
                    <div style="font-size:1.3rem; font-weight:700; color:#F1F5F9;">{score_label}</div>
                    <div style="color:#64748B; font-size:0.9rem;">Score de compatibilité IA</div>
                    <div style="margin-top:0.5rem; background:#334155; border-radius:8px; height:8px; width:220px;">
                        <div style="background:{'#22C55E' if score>=70 else '#F59E0B' if score>=40 else '#EF4444'};
                                    width:{score}%; height:100%; border-radius:8px; transition:width 1s;"></div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Colonnes : points forts / gaps
            col_pf, col_gap = st.columns(2)

            with col_pf:
                st.markdown("### ✅ Points Forts")
                points_forts = analyse.get("points_forts", [])
                if points_forts:
                    for pf in points_forts:
                        st.markdown(f"""
                        <div style="background:rgba(34,197,94,0.1); border-left:3px solid #22C55E;
                                    padding:0.6rem 1rem; margin:0.4rem 0; border-radius:0 8px 8px 0;">
                            ✅ {pf}
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    st.caption("Lancez l'analyse pour voir les points forts.")

            with col_gap:
                st.markdown("### ⚠️ Compétences Manquantes (Gaps)")
                gaps = offre_active.gaps
                if gaps:
                    for gap in gaps:
                        st.markdown(f"""
                        <div style="background:rgba(239,68,68,0.1); border-left:3px solid #EF4444;
                                    padding:0.6rem 1rem; margin:0.4rem 0; border-radius:0 8px 8px 0;">
                            ⚠️ {gap}
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    st.success("Aucun gap majeur détecté !")

            # Recommandation IA
            if analyse.get("recommandation"):
                st.markdown("### 💡 Recommandation IA")
                st.markdown(f"""
                <div class="afrit-card" style="border-left:4px solid #3B82F6;">
                    <p style="color:#CBD5E1; margin:0; font-style:italic;">
                    💡 {analyse['recommandation']}
                    </p>
                </div>
                """, unsafe_allow_html=True)


# ==============================================================================
# TAB 3 : GÉNÉRATION — Lettre + CV PDF
# ==============================================================================
with tab_generation:
    st.markdown("## ✍️ Génération des Documents")

    offre_active = SessionManager.get_offre_active()
    cv_donnees   = SessionManager.get_cv_donnees()

    if not gemini_key:
        st.error("⚠️ Clé Gemini requise pour la génération de documents.")
    elif not offre_active or offre_active.score is None:
        st.info("🧠 Analysez d'abord une offre dans l'onglet **Analyse IA** pour générer les documents.")
    elif not cv_donnees:
        st.warning("📄 Uploadez votre CV dans la sidebar.")
    else:
        st.markdown(f"""
        <div class="afrit-card">
            <strong style="color:#3B82F6;">Génération pour :</strong>
            {offre_active.titre} @ {offre_active.entreprise}
            <span style="float:right; color:#22C55E;">Score : {offre_active.score}/100</span>
        </div>
        """, unsafe_allow_html=True)

        # Paramètres de personnalisation
        col_g1, col_g2 = st.columns(2)
        with col_g1:
            nom_entreprise_gen = st.text_input(
                "Nom exact de l'entreprise",
                value=offre_active.entreprise,
                key="nom_entreprise_gen",
            )
        with col_g2:
            nom_poste_gen = st.text_input(
                "Intitulé exact du poste",
                value=offre_active.titre,
                key="nom_poste_gen",
            )

        btn_generer = st.button(
            "✨ Générer Lettre + CV adaptés",
            type="primary",
            use_container_width=True,
            key="btn_generer_docs",
        )

        if btn_generer:
            barre_gen = st.progress(0, "Initialisation de la génération...")
            try:
                cerveau = GeminiBrain(api_key=gemini_key)

                barre_gen.progress(15, "Chargement des faits CV...")
                from core.brain import FactListCV
                fact_list = FactListCV(
                    competences=cv_donnees.competences,
                    experiences=cv_donnees.experiences,
                    formations=cv_donnees.formations,
                    langues=cv_donnees.langues,
                )

                barre_gen.progress(35, "Réécriture par Gemini (pipeline anti-hallucination)...")
                resultat_rewrite = cerveau.reecrire_documents(
                    fact_list=fact_list,
                    texte_offre=offre_active.description,
                    gaps=offre_active.gaps,
                    nom_candidat=nom_candidat or "Le candidat",
                    nom_poste=nom_poste_gen,
                    nom_entreprise=nom_entreprise_gen,
                )

                barre_gen.progress(65, "Génération du PDF Lettre...")
                # Génération PDF lettre de motivation
                pdf_lettre = generer_lettre_pdf(
                    contenu_lettre=resultat_rewrite.lettre_motivation,
                    nom_candidat=nom_candidat or "Candidat",
                    email_candidat=email_cand or "email@exemple.fr",
                    telephone=tel_cand or "+33 6 00 00 00 00",
                    nom_poste=nom_poste_gen,
                    nom_entreprise=nom_entreprise_gen,
                )

                barre_gen.progress(85, "Génération du PDF CV adapté...")
                # Génération PDF CV adapté
                pdf_cv = generer_cv_pdf(
                    donnees_cv=fact_list.dict(),
                    texte_adapte=resultat_rewrite.cv_adapte,
                    nom_candidat=nom_candidat or "Candidat",
                    email=email_cand or "email@exemple.fr",
                    telephone=tel_cand or "+33 6 00 00 00 00",
                    titre_poste_vise=nom_poste_gen,
                )

                # Sauvegarde en session
                SessionManager.set_lettre(offre_active.url, resultat_rewrite.lettre_motivation)
                SessionManager.set_cv_adapte(offre_active.url, resultat_rewrite.cv_adapte)
                st.session_state["_pdf_lettre"] = pdf_lettre
                st.session_state["_pdf_cv"]     = pdf_cv
                st.session_state["_modifications"] = resultat_rewrite.modifications_apportees

                barre_gen.progress(100, "Documents générés !")
                st.rerun()

            except Exception as e:
                barre_gen.empty()
                st.error(f"Erreur génération : {e}", icon="❌")

        # --- Affichage des documents générés ---
        lettre_texte = SessionManager.get_lettre(offre_active.url)
        if lettre_texte:
            st.divider()
            st.success("✅ Documents générés avec succès !", icon="🎉")

            # Modifications IA
            mods = st.session_state.get("_modifications", [])
            if mods:
                with st.expander("🔍 Modifications apportées par l'IA"):
                    for mod in mods:
                        st.markdown(f"• {mod}")

            # Colonnes de prévisualisation
            col_preview1, col_preview2 = st.columns(2)

            with col_preview1:
                st.markdown("### 📝 Lettre de Motivation")
                st.text_area(
                    "Aperçu",
                    lettre_texte,
                    height=350,
                    key="preview_lettre",
                )
                # Bouton téléchargement PDF
                pdf_lettre = st.session_state.get("_pdf_lettre", b"")
                if pdf_lettre:
                    st.download_button(
                        label="⬇️ Télécharger la Lettre (PDF)",
                        data=pdf_lettre,
                        file_name=f"lettre_{nom_poste_gen.replace(' ', '_')}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        key="dl_lettre",
                    )

            with col_preview2:
                st.markdown("### 📋 CV Adapté (Accroche)")
                cv_adapte_texte = SessionManager.get_cv_adapte(offre_active.url)
                st.text_area(
                    "Accroche réécrite",
                    cv_adapte_texte or "",
                    height=150,
                    key="preview_cv_adapte",
                )
                pdf_cv = st.session_state.get("_pdf_cv", b"")
                if pdf_cv:
                    st.download_button(
                        label="⬇️ Télécharger le CV Adapté (PDF)",
                        data=pdf_cv,
                        file_name=f"cv_adapte_{nom_poste_gen.replace(' ', '_')}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        key="dl_cv",
                    )


# ==============================================================================
# TAB 4 : SUIVI — Google Sheets + Gmail
# ==============================================================================
with tab_suivi:
    st.markdown("## 📊 Suivi des Candidatures")

    # --- Section : Google Sheets ---
    st.markdown("### 📋 Enregistrer dans Google Sheets")

    offre_active = SessionManager.get_offre_active()

    if not SessionManager.is_google_auth():
        st.warning(
            "🔒 Connectez votre compte Google dans la sidebar pour synchroniser vos candidatures.",
            icon="⚠️",
        )
    elif not offre_active:
        st.info("Sélectionnez et analysez une offre avant de l'enregistrer.")
    else:
        col_suivi1, col_suivi2 = st.columns([2, 1])

        with col_suivi1:
            notes_cand = st.text_area(
                "Notes personnelles",
                placeholder="Contact : M. Dupont, RDV prévu le 15/04...",
                key="notes_candidature",
                height=80,
            )

        with col_suivi2:
            btn_sheets = st.button(
                "📋 Enregistrer dans Sheets",
                use_container_width=True,
                type="primary",
                key="btn_save_sheets",
                disabled=not sheets_id,
            )

        if btn_sheets and sheets_id:
            google_svc = st.session_state.get("_google_service")
            if google_svc:
                with st.spinner("Enregistrement dans Google Sheets..."):
                    succes = google_svc.enregistrer_candidature(
                        spreadsheet_id=sheets_id,
                        titre=offre_active.titre,
                        entreprise=offre_active.entreprise,
                        localisation=offre_active.localisation,
                        source=offre_active.source,
                        score=offre_active.score or 0,
                        url_offre=offre_active.url,
                        notes=notes_cand,
                    )
                    if succes:
                        offre_active.statut = "candidaté"
                        st.success("✅ Candidature enregistrée dans Google Sheets !", icon="✅")
                    else:
                        st.error("Erreur lors de l'enregistrement. Vérifiez l'ID Sheets.")

    st.divider()

    # --- Section : Brouillon Gmail ---
    st.markdown("### ✉️ Créer un Brouillon Gmail")

    lettre_texte = SessionManager.get_lettre(offre_active.url) if offre_active else None

    if not SessionManager.is_google_auth():
        st.warning("🔒 Authentification Google requise.", icon="⚠️")
    elif not lettre_texte:
        st.info("Générez d'abord votre lettre de motivation dans l'onglet **Génération**.")
    else:
        col_gmail1, col_gmail2 = st.columns([2, 1])

        with col_gmail1:
            email_destinataire = st.text_input(
                "Email de l'entreprise / recruteur",
                placeholder="recrutement@entreprise.fr",
                key="email_destinataire",
            )
            sujet_mail = st.text_input(
                "Objet du mail",
                value=f"Candidature — {offre_active.titre if offre_active else ''} — {nom_candidat or 'Candidat'}",
                key="sujet_mail",
            )

        with col_gmail2:
            joindre_pdf = st.checkbox("Joindre la lettre en PDF", value=True, key="joindre_pdf")
            btn_gmail = st.button(
                "✉️ Créer le Brouillon Gmail",
                use_container_width=True,
                type="primary",
                key="btn_create_draft",
                disabled=not email_destinataire,
            )

        if btn_gmail and email_destinataire:
            google_svc = st.session_state.get("_google_service")
            if google_svc:
                with st.spinner("Création du brouillon dans Gmail..."):
                    # Formatage HTML de la lettre
                    corps_html = f"""
                    <html><body style="font-family: Arial, sans-serif; max-width:700px; margin:auto;">
                    <p>Madame, Monsieur,</p>
                    {"".join(f"<p>{p.strip()}</p>" for p in lettre_texte.split(chr(10)+chr(10)) if p.strip())}
                    <p style="margin-top:2rem;">Cordialement,<br>
                    <strong>{nom_candidat or 'Le candidat'}</strong><br>
                    {email_cand or ''} | {tel_cand or ''}</p>
                    </body></html>
                    """

                    pdf_pj = st.session_state.get("_pdf_lettre") if joindre_pdf else None

                    draft_id = google_svc.creer_brouillon(
                        destinataire=email_destinataire,
                        sujet=sujet_mail,
                        corps_html=corps_html,
                        pdf_bytes=pdf_pj,
                        nom_pdf=f"lettre_{(offre_active.titre if offre_active else 'candidature').replace(' ', '_')}.pdf",
                    )

                    if draft_id:
                        st.success(f"✅ Brouillon Gmail créé ! Retrouvez-le dans vos brouillons.", icon="✉️")
                        st.info("💡 Ouvrez Gmail, vérifiez votre brouillon, personnalisez si besoin, puis envoyez.")
                    else:
                        st.error("Erreur lors de la création du brouillon.")

    st.divider()

    # --- Tableau de synthèse des candidatures ---
    st.markdown("### 📊 Récapitulatif des Candidatures")
    toutes_offres = SessionManager.get_offres()

    if not toutes_offres:
        st.info("Scannez des offres pour les voir apparaître ici.")
    else:
        # Construction du tableau
        import pandas as pd
        data_tableau = []
        for o in toutes_offres:
            data_tableau.append({
                "Titre":       o.titre,
                "Entreprise":  o.entreprise,
                "Lieu":        o.localisation,
                "Source":      o.source,
                "Score IA":    f"{o.score}/100" if o.score is not None else "—",
                "Statut":      o.statut.capitalize(),
                "Gaps":        len(o.gaps),
            })
        df = pd.DataFrame(data_tableau)
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Score IA": st.column_config.TextColumn("Score IA 🎯"),
                "Statut":   st.column_config.TextColumn("Statut"),
                "Gaps":     st.column_config.NumberColumn("Gaps ⚠️"),
            }
        )

        # Bouton export CSV
        csv_export = df.to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            label="⬇️ Exporter en CSV",
            data=csv_export,
            file_name="auto_afrit_candidatures.csv",
            mime="text/csv",
            key="dl_csv",
        )


# ==============================================================================
# TAB 5 : GUIDE — Manuel d'utilisation pour nouveaux utilisateurs
# ==============================================================================
with tab_guide:
    st.markdown("## 📖 Manuel d'Utilisation")
    st.markdown("""
    <p style="color:#94A3B8; margin-top:-0.5rem; margin-bottom:1.5rem;">
    Bienvenue sur <strong style="color:#3B82F6;">Auto-Afrit</strong> !
    Ce guide vous explique comment configurer et utiliser l'outil étape par étape.
    Partagez ce projet avec n'importe qui — ce guide s'adresse aux nouveaux utilisateurs.
    </p>
    """, unsafe_allow_html=True)

    # ─── SECTION 1 : Prérequis ───────────────────────────────────────────────
    st.markdown("### 🛠️ Prérequis — Ce dont vous avez besoin")
    st.markdown("""
    <div class="afrit-card">
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:1rem;">
            <div>
                <div style="color:#3B82F6; font-weight:600; margin-bottom:0.4rem;">✅ Obligatoire</div>
                <ul style="margin:0; padding-left:1.2rem; color:#CBD5E1; font-size:0.9rem; line-height:2;">
                    <li>Python 3.12+ installé sur votre machine</li>
                    <li>Un compte Google (Gmail)</li>
                    <li>Une clé API Google Gemini <em>(gratuite)</em></li>
                    <li>Votre CV au format PDF</li>
                </ul>
            </div>
            <div>
                <div style="color:#94A3B8; font-weight:600; margin-bottom:0.4rem;">⚡ Optionnel</div>
                <ul style="margin:0; padding-left:1.2rem; color:#94A3B8; font-size:0.9rem; line-height:2;">
                    <li>Google Sheets (pour le suivi)</li>
                    <li>OAuth2 Google configuré (Gmail drafts)</li>
                    <li>Identifiants API France Travail</li>
                    <li>Chrome installé (pour le scraping Playwright)</li>
                </ul>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    # ─── SECTION 2 : Installation ────────────────────────────────────────────
    st.markdown("### 🚀 Étape 1 — Installation du projet")

    st.markdown("""
    <div class="guide-step">
        <div class="guide-step-num">1</div>
        <div style="flex:1;">
            <div class="guide-badge badge-required">OBLIGATOIRE</div>
            <div style="color:#F1F5F9; font-weight:600; margin-bottom:0.3rem;">Cloner ou télécharger le projet</div>
            <div style="color:#94A3B8; font-size:0.88rem;">Récupérez les fichiers du projet dans un dossier local (ex: <code style="background:#0F172A; padding:0.1rem 0.4rem; border-radius:4px; color:#93C5FD;">C:/projets/auto-afrit/</code>)</div>
        </div>
    </div>
    <div class="guide-step">
        <div class="guide-step-num">2</div>
        <div style="flex:1;">
            <div class="guide-badge badge-required">OBLIGATOIRE</div>
            <div style="color:#F1F5F9; font-weight:600; margin-bottom:0.3rem;">Installer les dépendances Python</div>
            <div style="color:#94A3B8; font-size:0.88rem; margin-bottom:0.5rem;">Ouvrez un terminal dans le dossier du projet et exécutez :</div>
            <code style="display:block; background:#0F172A; padding:0.6rem 1rem; border-radius:8px; color:#93C5FD; font-size:0.85rem; border:1px solid #2D3F55;">pip install -r requirements.txt</code>
        </div>
    </div>
    <div class="guide-step">
        <div class="guide-step-num">3</div>
        <div style="flex:1;">
            <div class="guide-badge badge-optional">OPTIONNEL</div>
            <div style="color:#F1F5F9; font-weight:600; margin-bottom:0.3rem;">Installer les navigateurs Playwright</div>
            <div style="color:#94A3B8; font-size:0.88rem; margin-bottom:0.5rem;">Nécessaire uniquement pour le scraping LinkedIn / Indeed :</div>
            <code style="display:block; background:#0F172A; padding:0.6rem 1rem; border-radius:8px; color:#93C5FD; font-size:0.85rem; border:1px solid #2D3F55;">playwright install chrome</code>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    # ─── SECTION 3 : Clé Gemini ──────────────────────────────────────────────
    st.markdown("### 🔑 Étape 2 — Obtenir votre clé API Google Gemini (gratuite)")

    col_g1, col_g2 = st.columns([1, 1])
    with col_g1:
        st.markdown("""
        <div class="guide-step" style="flex-direction:column; gap:0.6rem;">
            <div style="display:flex; gap:1rem; align-items:center;">
                <div class="guide-step-num">A</div>
                <div style="color:#F1F5F9; font-weight:600;">Créer votre clé sur Google AI Studio</div>
            </div>
            <ol style="color:#94A3B8; font-size:0.88rem; line-height:1.9; padding-left:1.4rem; margin:0;">
                <li>Allez sur <strong style="color:#3B82F6;">aistudio.google.com</strong></li>
                <li>Connectez-vous avec votre compte Google</li>
                <li>Cliquez sur <strong>"Get API key"</strong> → <strong>"Create API key"</strong></li>
                <li>Copiez la clé générée (commence par <code style="color:#93C5FD;">AIza...</code>)</li>
            </ol>
        </div>
        <div class="guide-step" style="flex-direction:column; gap:0.6rem;">
            <div style="display:flex; gap:1rem; align-items:center;">
                <div class="guide-step-num">B</div>
                <div style="color:#F1F5F9; font-weight:600;">Configurer la clé dans l'application</div>
            </div>
            <ul style="color:#94A3B8; font-size:0.88rem; line-height:1.9; padding-left:1.4rem; margin:0;">
                <li>Collez la clé dans la <strong>sidebar gauche</strong> → champ <em>"Clé API Google Gemini"</em></li>
                <li><strong>OU</strong> ajoutez-la dans <code style="color:#93C5FD;">.streamlit/secrets.toml</code> :<br>
                <code style="background:#0F172A; padding:0.2rem 0.5rem; border-radius:4px; color:#F59E0B; font-size:0.82rem;">GEMINI_API_KEY = "AIza..."</code></li>
            </ul>
        </div>
        """, unsafe_allow_html=True)
    with col_g2:
        st.markdown("""
        <div class="afrit-card" style="border-left:3px solid #22C55E; height:100%;">
            <div style="color:#22C55E; font-weight:600; margin-bottom:0.6rem;">💡 Quota gratuit Gemini 1.5 Flash</div>
            <table style="width:100%; color:#94A3B8; font-size:0.85rem; border-collapse:collapse;">
                <tr style="border-bottom:1px solid #2D3F55;">
                    <td style="padding:0.4rem 0;">Requêtes / minute</td>
                    <td style="color:#F1F5F9; text-align:right;">15 RPM</td>
                </tr>
                <tr style="border-bottom:1px solid #2D3F55;">
                    <td style="padding:0.4rem 0;">Requêtes / jour</td>
                    <td style="color:#22C55E; text-align:right; font-weight:600;">1 500 RPD</td>
                </tr>
                <tr style="border-bottom:1px solid #2D3F55;">
                    <td style="padding:0.4rem 0;">Tokens / minute</td>
                    <td style="color:#F1F5F9; text-align:right;">1 M TPM</td>
                </tr>
                <tr>
                    <td style="padding:0.4rem 0;">Coût</td>
                    <td style="color:#22C55E; text-align:right; font-weight:700;">100% Gratuit</td>
                </tr>
            </table>
            <div style="color:#64748B; font-size:0.78rem; margin-top:0.8rem;">
                ✅ Largement suffisant pour une utilisation personnelle quotidienne.
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.divider()

    # ─── SECTION 4 : Secrets TOML ────────────────────────────────────────────
    st.markdown("### 📁 Étape 3 — Configurer `secrets.toml` (recommandé)")
    st.markdown("""
    <div class="afrit-card" style="border-left:3px solid #F59E0B;">
        <div style="color:#F59E0B; font-weight:600; margin-bottom:0.5rem;">⚠️ Sécurité — Ne jamais mettre vos clés dans le code source</div>
        <p style="color:#94A3B8; font-size:0.88rem; margin-bottom:0.8rem;">
        Créez ou modifiez le fichier <code style="color:#93C5FD;">.streamlit/secrets.toml</code> dans le dossier du projet.
        Ce fichier est déjà dans le <code>.gitignore</code> — vos clés ne seront jamais publiées sur Git.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.code("""# .streamlit/secrets.toml — À remplir avec VOS valeurs

# ── 1. Clé Google Gemini (OBLIGATOIRE) ──
GEMINI_API_KEY = "AIzaSy..."

# ── 2. API France Travail (optionnel) ──
# Créez un compte sur francetravail.io → Espace Partenaire
FRANCE_TRAVAIL_CLIENT_ID     = "votre_client_id"
FRANCE_TRAVAIL_CLIENT_SECRET = "votre_client_secret"

# ── 3. Google OAuth2 (optionnel — pour Sheets + Gmail) ──
# Suivez l'Étape 5 ci-dessous pour obtenir ces valeurs
[google_oauth]
type          = "authorized_user"
client_id     = "xxxx.apps.googleusercontent.com"
client_secret = "GOCSPX-xxxx"
refresh_token = "1//xxxx"
""", language="toml")

    st.divider()

    # ─── SECTION 5 : Lancement ───────────────────────────────────────────────
    st.markdown("### ▶️ Étape 4 — Lancer l'application")

    st.markdown("""
    <div class="guide-step">
        <div class="guide-step-num">1</div>
        <div style="flex:1;">
            <div style="color:#F1F5F9; font-weight:600; margin-bottom:0.4rem;">Lancer Streamlit en local</div>
            <code style="display:block; background:#0F172A; padding:0.6rem 1rem; border-radius:8px; color:#93C5FD; font-size:0.85rem; border:1px solid #2D3F55;">streamlit run app.py</code>
            <div style="color:#64748B; font-size:0.82rem; margin-top:0.4rem;">→ L'app s'ouvre automatiquement sur <strong style="color:#3B82F6;">http://localhost:8501</strong></div>
        </div>
    </div>
    <div class="guide-step">
        <div class="guide-step-num">2</div>
        <div style="flex:1;">
            <div class="guide-badge badge-tip">CONSEIL</div>
            <div style="color:#F1F5F9; font-weight:600; margin-bottom:0.4rem;">Déployer sur Streamlit Cloud (gratuit)</div>
            <ul style="color:#94A3B8; font-size:0.88rem; line-height:1.8; padding-left:1.2rem; margin:0;">
                <li>Mettez votre code sur un dépôt <strong>GitHub public</strong></li>
                <li>Allez sur <strong style="color:#3B82F6;">share.streamlit.io</strong> → "New app"</li>
                <li>Sélectionnez votre repo et le fichier <code style="color:#93C5FD;">app.py</code></li>
                <li>Dans <em>Settings → Secrets</em>, copiez le contenu de votre <code>secrets.toml</code></li>
                <li>Cliquez <strong>"Deploy"</strong> — votre app aura une URL publique en &lt;2 min ✅</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    # ─── SECTION 6 : Google OAuth2 ───────────────────────────────────────────
    st.markdown("### 🔐 Étape 5 — Configurer Google OAuth2 (optionnel)")
    st.info(
        "Cette étape est nécessaire uniquement si vous voulez **enregistrer dans Google Sheets** "
        "ou **créer des brouillons Gmail** automatiquement.",
        icon="ℹ️",
    )

    with st.expander("📋 Guide détaillé — Configuration OAuth2 Google (cliquez pour ouvrir)"):
        st.markdown("""
        #### A. Créer un projet Google Cloud
        1. Allez sur [console.cloud.google.com](https://console.cloud.google.com)
        2. Cliquez sur **"Nouveau projet"** → donnez-lui un nom (ex: `auto-afrit`)
        3. Activez les APIs suivantes dans **"Bibliothèque d'APIs"** :
           - `Google Sheets API`
           - `Gmail API`

        #### B. Créer des identifiants OAuth2
        1. Allez dans **APIs et services → Identifiants**
        2. Cliquez **"+ Créer des identifiants"** → **"ID client OAuth 2.0"**
        3. Type d'application : **Application de bureau**
        4. Téléchargez le fichier `credentials.json`

        #### C. Générer le refresh token
        Exécutez ce script Python une seule fois pour générer votre refresh token :
        """)

        st.code("""# Exécuter UNE SEULE FOIS dans un terminal pour générer le token
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/gmail.compose",
]

flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
creds = flow.run_local_server(port=0)

print("=== COPIEZ CES VALEURS DANS secrets.toml ===")
print(f"client_id     = '{creds.client_id}'")
print(f"client_secret = '{creds.client_secret}'")
print(f"refresh_token = '{creds.refresh_token}'")
""", language="python")

        st.markdown("""
        #### D. Remplir secrets.toml
        Copiez les valeurs affichées dans la section `[google_oauth]` de votre `secrets.toml`.

        #### E. Préparer votre Google Sheets
        1. Créez une nouvelle feuille Google Sheets
        2. Notez son **ID** dans l'URL : `docs.google.com/spreadsheets/d/**[ID ICI]**/edit`
        3. Collez cet ID dans la sidebar de l'application → champ **"ID Google Sheets"**
        """)

    st.divider()

    # ─── SECTION 7 : Workflow complet ────────────────────────────────────────
    st.markdown("### 🔄 Workflow complet — Utilisation au quotidien")

    st.markdown("""
    <div style="display:grid; grid-template-columns:repeat(5,1fr); gap:0.75rem; margin:1rem 0;">
        <div style="background:#1E293B; border:1px solid #2D3F55; border-radius:12px; padding:1rem; text-align:center;">
            <div style="font-size:1.8rem; margin-bottom:0.4rem;">📄</div>
            <div style="color:#3B82F6; font-weight:700; font-size:0.78rem; margin-bottom:0.3rem;">ÉTAPE 1</div>
            <div style="color:#F1F5F9; font-weight:600; font-size:0.88rem;">Configurer</div>
            <div style="color:#64748B; font-size:0.78rem; margin-top:0.3rem;">Sidebar : clé Gemini + upload CV</div>
        </div>
        <div style="background:#1E293B; border:1px solid #2D3F55; border-radius:12px; padding:1rem; text-align:center;">
            <div style="font-size:1.8rem; margin-bottom:0.4rem;">🔍</div>
            <div style="color:#3B82F6; font-weight:700; font-size:0.78rem; margin-bottom:0.3rem;">ÉTAPE 2</div>
            <div style="color:#F1F5F9; font-weight:600; font-size:0.88rem;">Scanner</div>
            <div style="color:#64748B; font-size:0.78rem; margin-top:0.3rem;">Onglet Scan : mots-clés ou URL</div>
        </div>
        <div style="background:#1E293B; border:1px solid #2D3F55; border-radius:12px; padding:1rem; text-align:center;">
            <div style="font-size:1.8rem; margin-bottom:0.4rem;">🧠</div>
            <div style="color:#3B82F6; font-weight:700; font-size:0.78rem; margin-bottom:0.3rem;">ÉTAPE 3</div>
            <div style="color:#F1F5F9; font-weight:600; font-size:0.88rem;">Analyser</div>
            <div style="color:#64748B; font-size:0.78rem; margin-top:0.3rem;">Score IA + gaps à combler</div>
        </div>
        <div style="background:#1E293B; border:1px solid #2D3F55; border-radius:12px; padding:1rem; text-align:center;">
            <div style="font-size:1.8rem; margin-bottom:0.4rem;">✍️</div>
            <div style="color:#3B82F6; font-weight:700; font-size:0.78rem; margin-bottom:0.3rem;">ÉTAPE 4</div>
            <div style="color:#F1F5F9; font-weight:600; font-size:0.88rem;">Générer</div>
            <div style="color:#64748B; font-size:0.78rem; margin-top:0.3rem;">Lettre + CV PDF adaptés</div>
        </div>
        <div style="background:#1E293B; border:1px solid #2D3F55; border-radius:12px; padding:1rem; text-align:center;">
            <div style="font-size:1.8rem; margin-bottom:0.4rem;">📊</div>
            <div style="color:#3B82F6; font-weight:700; font-size:0.78rem; margin-bottom:0.3rem;">ÉTAPE 5</div>
            <div style="color:#F1F5F9; font-weight:600; font-size:0.88rem;">Suivre</div>
            <div style="color:#64748B; font-size:0.78rem; margin-top:0.3rem;">Sheets + brouillon Gmail</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    # ─── SECTION 8 : FAQ ─────────────────────────────────────────────────────
    st.markdown("### ❓ Questions fréquentes")

    faq = [
        ("Ma clé Gemini ne fonctionne pas — que faire ?",
         "Vérifiez que la clé commence bien par <code>AIza</code>. Assurez-vous que l'API Gemini est activée dans votre console Google Cloud. "
         "Si vous avez un message d'erreur de quota, attendez quelques secondes entre les requêtes."),
        ("Le scraping LinkedIn / Indeed est bloqué ?",
         "Normal — ces plateformes utilisent des systèmes anti-bot avancés. Utilisez l'<strong>URL directe</strong> d'une offre que vous copiez manuellement depuis le navigateur, "
         "ou privilégiez <strong>France Travail</strong> qui dispose d'une API publique officielle sans restriction."),
        ("L'IA invente-t-elle des compétences dans ma lettre ?",
         "Non. Auto-Afrit utilise un pipeline en 3 étapes : d'abord les faits de votre CV sont extraits en JSON (source de vérité immuable), "
         "puis la réécriture est <strong>strictement contrainte</strong> à ces faits. Un appel de validation finale vérifie l'absence d'hallucination."),
        ("Comment partager l'app avec quelqu'un d'autre ?",
         "Partagez le dossier du projet (sans le <code>secrets.toml</code> !). Le destinataire doit créer <strong>son propre</strong> <code>secrets.toml</code> "
         "avec ses propres clés API. Ce guide lui expliquera tout. Pour un partage plus simple, déployez sur Streamlit Cloud (voir Étape 4)."),
        ("Puis-je utiliser mon propre modèle Gemini ?",
         "Oui — modifiez le paramètre <code>model_name</code> dans <code>core/brain.py</code>. "
         "Les modèles disponibles : <code>gemini-1.5-flash</code> (gratuit), <code>gemini-1.5-pro</code> (plus puissant, quota plus bas), "
         "<code>gemini-2.0-flash-exp</code> (expérimental 2026)."),
    ]

    for question, reponse in faq:
        with st.expander(f"▶ {question}"):
            st.markdown(f"<p style='color:#CBD5E1; font-size:0.9rem; line-height:1.7;'>{reponse}</p>",
                        unsafe_allow_html=True)

    st.divider()
    st.markdown("""
    <div style="text-align:center; padding:1.5rem; background:#1E293B; border-radius:12px; border:1px solid #2D3F55;">
        <div style="font-size:2rem; margin-bottom:0.5rem;">🚀</div>
        <div style="color:#F1F5F9; font-weight:600; font-size:1rem; margin-bottom:0.3rem;">Prêt à postuler ?</div>
        <div style="color:#64748B; font-size:0.88rem;">Commencez par configurer votre clé Gemini dans la sidebar, puis uploadez votre CV → Direction l'onglet <strong style="color:#3B82F6;">Scan Offres</strong> !</div>
    </div>
    """, unsafe_allow_html=True)


# ==============================================================================
# Pied de page
# ==============================================================================
st.divider()
st.markdown("""
<div style="text-align:center; color:#475569; font-size:0.78rem; padding:0.5rem 0 1.5rem;">
    🚀 <strong style="color:#64748B;">Auto-Afrit</strong> — Projet BTS SIO SLAM — Orléans, France — 2026 &nbsp;|&nbsp;
    Propulsé par <strong style="color:#64748B;">Google Gemini 1.5 Flash</strong> &nbsp;|&nbsp;
    Code : Python 3.12 + Streamlit
</div>
""", unsafe_allow_html=True)
