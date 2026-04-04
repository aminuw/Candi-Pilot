"""
AUTO-AFRIT — Moteur PDF (pdf_engine)
=====================================
Ce module génère les documents PDF finaux :
  - Lettre de motivation formatée et professionnelle
  - CV adapté avec mise en page moderne

Utilise fpdf2 pour la génération PDF.
Les documents respectent les standards français pour les candidatures BTS/alternance.

BTS SIO SLAM — Orléans, France — 2026
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Optional

from loguru import logger

try:
    from fpdf import FPDF, XPos, YPos
    FPDF_DISPONIBLE = True
except ImportError:
    FPDF_DISPONIBLE = False
    logger.warning("fpdf2 non disponible — génération PDF désactivée.")


# ==============================================================================
# Constantes de mise en page
# ==============================================================================

# Couleurs de la charte graphique (RVB)
COULEUR_PRIMAIRE   = (30, 64, 175)   # Bleu foncé professionnel
COULEUR_SECONDAIRE = (100, 116, 139) # Gris ardoise
COULEUR_TEXTE      = (17, 24, 39)    # Presque noir
COULEUR_FOND_CLAIR = (248, 250, 252) # Blanc légèrement grisé
COULEUR_ACCENT     = (59, 130, 246)  # Bleu accent (scores, séparateurs)

# Marges (en mm)
MARGE_GAUCHE  = 20
MARGE_DROITE  = 20
MARGE_HAUT    = 20
MARGE_BAS     = 20

# Polices
POLICE_PRINCIPALE = "Helvetica"  # Police système — pas besoin de fichier TTF
TAILLE_TITRE      = 18
TAILLE_SOUS_TITRE = 13
TAILLE_NORMAL     = 11
TAILLE_PETIT      = 9


# ==============================================================================
# Classe de base PDF
# ==============================================================================

class PDFBase(FPDF):
    """
    Classe de base pour tous les documents PDF auto-afrit.
    Ajoute le pied de page automatique.
    """

    def footer(self) -> None:
        """Pied de page avec numérotation et mention auto-afrit."""
        self.set_y(-15)
        self.set_font(POLICE_PRINCIPALE, "I", 8)
        self.set_text_color(*COULEUR_SECONDAIRE)
        self.cell(0, 5, f"Généré par auto-afrit - {datetime.now().strftime('%d/%m/%Y')}", align="C")
        self.set_y(-10)
        self.cell(0, 5, f"Page {self.page_no()}", align="C")


# ==============================================================================
# Utilitaire de nettoyage de texte (anti-crash FPDF)
# ==============================================================================
def sanitize_text(text: str) -> str:
    """Remplace les caractères Unicode non supportés par la police standard (Helvetica/Windows-1252)."""
    if not text:
        return ""
    replacements = {
        "•": "-", "▸": "-", "✉": "Email:", "📞": "Tel:", "🔗": "Web:",
        "’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-",
        "…": "...", "€": "EUR", "œ": "oe", "Œ": "OE", "✓": "v", "✔": "v"
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    # Encode with 'ignore' or just leave the '?' from standard encode without replacing ALL user '?' 
    # Actually, the simplest is to encode with 'ignore' to just strip unsupported characters.
    return text.encode('windows-1252', 'ignore').decode('windows-1252')

# ==============================================================================
# Génération de la Lettre de Motivation
# ==============================================================================

def generer_lettre_pdf(
    contenu_lettre: str,
    nom_candidat: str,
    email_candidat: str,
    telephone: str,
    nom_poste: str,
    nom_entreprise: str,
    ville: str = "Orléans",
) -> bytes:
    contenu_lettre = sanitize_text(contenu_lettre)
    nom_candidat = sanitize_text(nom_candidat)
    email_candidat = sanitize_text(email_candidat)
    telephone = sanitize_text(telephone)
    nom_poste = sanitize_text(nom_poste)
    nom_entreprise = sanitize_text(nom_entreprise)
    ville = sanitize_text(ville)
    """
    Génère un PDF de lettre de motivation professionnel.

    Args:
        contenu_lettre: Texte de la lettre généré par l'IA
        nom_candidat: Nom complet du candidat
        email_candidat: Email du candidat
        telephone: Numéro de téléphone
        nom_poste: Intitulé du poste visé
        nom_entreprise: Nom de l'entreprise destinataire
        ville: Ville du candidat (pour la date)

    Returns:
        bytes: Contenu du PDF en mémoire
    """
    if not FPDF_DISPONIBLE:
        logger.error("fpdf2 non disponible — impossible de générer le PDF.")
        return b""

    try:
        pdf = PDFBase(orientation="P", unit="mm", format="A4")
        pdf.set_margins(MARGE_GAUCHE, MARGE_HAUT, MARGE_DROITE)
        pdf.set_auto_page_break(auto=True, margin=MARGE_BAS)
        pdf.add_page()

        # --- En-tête candidat (bandeau coloré) --------------------------------
        pdf.set_fill_color(*COULEUR_PRIMAIRE)
        pdf.rect(0, 0, 210, 35, "F")  # Bandeau bleu en haut

        pdf.set_y(8)
        pdf.set_font(POLICE_PRINCIPALE, "B", TAILLE_TITRE)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(0, 8, nom_candidat.upper(), align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font(POLICE_PRINCIPALE, "", TAILLE_PETIT)
        pdf.set_text_color(200, 220, 255)
        coordonnees = f"{email_candidat}  -  {telephone}"
        pdf.cell(0, 6, coordonnees, align="C")

        # --- Informations de date et lieu -------------------------------------
        pdf.set_y(42)
        pdf.set_font(POLICE_PRINCIPALE, "", TAILLE_NORMAL)
        pdf.set_text_color(*COULEUR_TEXTE)
        date_formatee = datetime.now().strftime("%d %B %Y").lower()
        # Capitaliser le premier mot (le jour n'est pas capitalisé en FR)
        pdf.cell(
            0, 6,
            f"{ville}, le {date_formatee}",
            align="R",
            new_x=XPos.LMARGIN, new_y=YPos.NEXT,
        )

        pdf.ln(4)

        # --- Bloc destinataire ------------------------------------------------
        pdf.set_font(POLICE_PRINCIPALE, "B", TAILLE_NORMAL)
        pdf.set_text_color(*COULEUR_PRIMAIRE)
        pdf.cell(0, 6, f"À l'attention du service des Ressources Humaines",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font(POLICE_PRINCIPALE, "", TAILLE_NORMAL)
        pdf.set_text_color(*COULEUR_TEXTE)
        pdf.cell(0, 6, nom_entreprise, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.ln(4)

        # --- Objet de la lettre -----------------------------------------------
        pdf.set_fill_color(*COULEUR_FOND_CLAIR)
        pdf.set_font(POLICE_PRINCIPALE, "B", TAILLE_NORMAL)
        pdf.set_text_color(*COULEUR_PRIMAIRE)
        pdf.multi_cell(
            0, 7,
            f"Objet : Candidature au poste de {nom_poste}",
            fill=True, border=0,
            new_x=XPos.LMARGIN, new_y=YPos.NEXT,
        )

        pdf.ln(4)

        # --- Corps de la lettre -----------------------------------------------
        pdf.set_font(POLICE_PRINCIPALE, "", TAILLE_NORMAL)
        pdf.set_text_color(*COULEUR_TEXTE)

        # Découpe le texte en paragraphes et les insère
        paragraphes = contenu_lettre.strip().split("\n\n")
        for paragraphe in paragraphes:
            if paragraphe.strip():
                pdf.multi_cell(
                    0, 6,
                    paragraphe.strip().replace("\n", " "),
                    align="J",  # Justifié
                    new_x=XPos.LMARGIN, new_y=YPos.NEXT,
                )
                pdf.ln(3)

        # --- Formule de politesse et signature --------------------------------
        pdf.ln(6)
        pdf.set_font(POLICE_PRINCIPALE, "", TAILLE_NORMAL)
        formule = (
            "Dans l'attente d'un entretien, veuillez agréer, Madame, Monsieur, "
            "l'expression de mes salutations distinguées."
        )
        pdf.multi_cell(0, 6, formule, align="J", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.ln(10)
        pdf.set_font(POLICE_PRINCIPALE, "B", TAILLE_NORMAL)
        pdf.set_text_color(*COULEUR_PRIMAIRE)
        pdf.cell(0, 6, nom_candidat, align="R")

        # Retour des bytes en mémoire
        buffer = BytesIO()
        buffer.write(pdf.output())
        return buffer.getvalue()

    except Exception as e:
        logger.error(f"Erreur génération lettre PDF : {e}")
        return b""


# ==============================================================================
# Génération du CV adapté
# ==============================================================================

def generer_cv_pdf(
    donnees_cv: dict,
    texte_adapte: str,
    nom_candidat: str,
    email: str,
    telephone: str,
    linkedin_url: str = "",
    titre_poste_vise: str = "",
) -> bytes:
    """
    Génère un CV professionnel en PDF avec mise en page moderne.

    Args:
        donnees_cv: Dictionnaire des données structurées (FactListCV.dict())
        texte_adapte: Résumé/accroche réécrit par l'IA pour ce poste
        nom_candidat: Nom complet du candidat
        email: Email du candidat
        telephone: Téléphone du candidat
        linkedin_url: URL du profil LinkedIn (optionnel)
        titre_poste_vise: Intitulé du poste visé (affiché sous le nom)

    Returns:
        bytes: Contenu du PDF CV en mémoire
    """
    nom_candidat = sanitize_text(nom_candidat)
    email = sanitize_text(email)
    telephone = sanitize_text(telephone)
    linkedin_url = sanitize_text(linkedin_url)
    titre_poste_vise = sanitize_text(titre_poste_vise)
    texte_adapte = sanitize_text(texte_adapte)
    
    # Nettoyage profond du dictionnaire
    for key in ["competences", "langues"]:
        if key in donnees_cv:
            donnees_cv[key] = [sanitize_text(val) for val in donnees_cv[key]]
    for key in ["experiences", "formations"]:
        if key in donnees_cv:
            for item in donnees_cv[key]:
                for k, v in item.items():
                    if isinstance(v, str):
                        item[k] = sanitize_text(v)

    if not FPDF_DISPONIBLE:
        return b""

    try:
        pdf = PDFBase(orientation="P", unit="mm", format="A4")
        pdf.set_margins(MARGE_GAUCHE, MARGE_HAUT, MARGE_DROITE)
        pdf.set_auto_page_break(auto=True, margin=MARGE_BAS)
        pdf.add_page()

        largeur_utile = 210 - MARGE_GAUCHE - MARGE_DROITE  # ~170mm

        # --- En-tête avec bande latérale gauche colorée -----------------------
        # Bande bleue verticale gauche
        pdf.set_fill_color(*COULEUR_PRIMAIRE)
        pdf.rect(0, 0, 65, 297, "F")  # Colonne gauche bleue

        # Nom du candidat
        pdf.set_xy(MARGE_GAUCHE, MARGE_HAUT)
        pdf.set_font(POLICE_PRINCIPALE, "B", 16)
        pdf.set_text_color(255, 255, 255)
        prenom, *reste = nom_candidat.split(" ", 1)
        pdf.cell(65 - MARGE_GAUCHE, 8, prenom.upper(), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font(POLICE_PRINCIPALE, "", 14)
        if reste:
            pdf.set_x(MARGE_GAUCHE)
            pdf.cell(65 - MARGE_GAUCHE, 7, reste[0].upper(), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        # Titre de poste visé
        if titre_poste_vise:
            pdf.set_x(MARGE_GAUCHE)
            pdf.set_font(POLICE_PRINCIPALE, "I", 9)
            pdf.set_text_color(180, 210, 255)
            pdf.multi_cell(65 - MARGE_GAUCHE, 5, titre_poste_vise)

        pdf.set_y(55)

        # --- Contact gauche ---------------------------------------------------
        def section_gauche(titre: str) -> None:
            """Ajoute un titre de section dans la colonne gauche."""
            pdf.set_x(MARGE_GAUCHE)
            pdf.ln(4)
            pdf.set_font(POLICE_PRINCIPALE, "B", 9)
            pdf.set_text_color(255, 255, 255)
            pdf.cell(0, 5, titre.upper(), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            # Ligne de séparation
            pdf.set_x(MARGE_GAUCHE)
            pdf.set_draw_color(120, 160, 255)
            pdf.line(MARGE_GAUCHE, pdf.get_y(), 60, pdf.get_y())
            pdf.ln(2)

        def item_gauche(texte: str, taille: int = 8) -> None:
            """Ajoute un élément dans la colonne gauche."""
            pdf.set_x(MARGE_GAUCHE)
            pdf.set_font(POLICE_PRINCIPALE, "", taille)
            pdf.set_text_color(220, 235, 255)
            pdf.multi_cell(65 - MARGE_GAUCHE, 4.5, texte)

        # Contact
        section_gauche("Contact")
        item_gauche(f"Email : {email}")
        item_gauche(f"Tel : {telephone}")
        if linkedin_url:
            item_gauche(f"Web : {linkedin_url}")

        # Compétences
        section_gauche("Compétences")
        for comp in donnees_cv.get("competences", [])[:12]:
            item_gauche(f"-  {comp}")

        # Langues
        if donnees_cv.get("langues"):
            section_gauche("Langues")
            for langue in donnees_cv["langues"]:
                item_gauche(f"-  {langue}")

        # --- Colonne droite (contenu principal) -------------------------------
        pos_droite_x = 70
        largeur_droite = 210 - pos_droite_x - MARGE_DROITE

        # Accroche / résumé adapté
        pdf.set_xy(pos_droite_x, MARGE_HAUT)
        pdf.set_font(POLICE_PRINCIPALE, "B", TAILLE_SOUS_TITRE)
        pdf.set_text_color(*COULEUR_PRIMAIRE)
        pdf.cell(largeur_droite, 8, "PROFIL", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_x(pos_droite_x)
        pdf.set_fill_color(*COULEUR_FOND_CLAIR)
        pdf.set_font(POLICE_PRINCIPALE, "", 9)
        pdf.set_text_color(*COULEUR_TEXTE)
        pdf.multi_cell(largeur_droite, 4.5, texte_adapte[:400], fill=True)

        def section_droite(titre: str) -> None:
            """Ajoute un titre de section dans la colonne droite."""
            pdf.set_x(pos_droite_x)
            pdf.ln(5)
            pdf.set_font(POLICE_PRINCIPALE, "B", TAILLE_SOUS_TITRE)
            pdf.set_text_color(*COULEUR_PRIMAIRE)
            pdf.cell(largeur_droite, 7, titre.upper(),
                     new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_x(pos_droite_x)
            pdf.set_draw_color(*COULEUR_PRIMAIRE)
            pdf.line(pos_droite_x, pdf.get_y(), pos_droite_x + largeur_droite, pdf.get_y())
            pdf.ln(2)

        # Expériences professionnelles
        experiences = donnees_cv.get("experiences", [])
        if experiences:
            section_droite("Expériences")
            for exp in experiences[:4]:
                pdf.set_x(pos_droite_x)
                pdf.set_font(POLICE_PRINCIPALE, "B", 10)
                pdf.set_text_color(*COULEUR_TEXTE)

                poste  = exp.get("poste", exp.get("titre", ""))
                entreprise_exp = exp.get("entreprise", "")
                periode = exp.get("periode", exp.get("dates", ""))

                pdf.cell(largeur_droite - 30, 5, poste, new_x=XPos.RIGHT)
                pdf.set_font(POLICE_PRINCIPALE, "", 8)
                pdf.set_text_color(*COULEUR_SECONDAIRE)
                pdf.cell(30, 5, periode, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

                pdf.set_x(pos_droite_x)
                pdf.set_font(POLICE_PRINCIPALE, "I", 9)
                pdf.set_text_color(*COULEUR_SECONDAIRE)
                pdf.cell(largeur_droite, 4, entreprise_exp, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

                description_exp = exp.get("description", "")
                if description_exp:
                    pdf.set_x(pos_droite_x)
                    pdf.set_font(POLICE_PRINCIPALE, "", 9)
                    pdf.set_text_color(*COULEUR_TEXTE)
                    pdf.multi_cell(largeur_droite, 4, description_exp[:200])

                pdf.ln(2)

        # Formations / Diplômes
        formations = donnees_cv.get("formations", [])
        if formations:
            section_droite("Formation")
            for formation in formations[:3]:
                pdf.set_x(pos_droite_x)
                diplome   = formation.get("diplome", formation.get("intitule", ""))
                ecole     = formation.get("ecole", formation.get("etablissement", ""))
                annee_form = formation.get("annee", formation.get("dates", ""))

                pdf.set_font(POLICE_PRINCIPALE, "B", 10)
                pdf.set_text_color(*COULEUR_TEXTE)
                pdf.cell(largeur_droite - 25, 5, diplome, new_x=XPos.RIGHT)
                pdf.set_font(POLICE_PRINCIPALE, "", 8)
                pdf.set_text_color(*COULEUR_SECONDAIRE)
                pdf.cell(25, 5, annee_form, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

                pdf.set_x(pos_droite_x)
                pdf.set_font(POLICE_PRINCIPALE, "I", 9)
                pdf.cell(largeur_droite, 4, ecole, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                pdf.ln(2)

        # Retour en mémoire
        buffer = BytesIO()
        buffer.write(pdf.output())
        return buffer.getvalue()

    except Exception as e:
        logger.error(f"Erreur génération CV PDF : {e}")
        return b""


# ==============================================================================
# Utilitaire : extraction de texte depuis un PDF uploadé
# ==============================================================================

def extraire_texte_pdf(pdf_bytes: bytes) -> str:
    """
    Extrait le texte brut d'un PDF uploadé par l'utilisateur.
    Utilisé pour lire le CV source avant de l'envoyer à Gemini.

    Args:
        pdf_bytes: Contenu binaire du PDF

    Returns:
        str: Texte brut extrait du PDF
    """
    try:
        # Essai avec pypdf (inclus dans fpdf2 ou à installer séparément)
        from io import BytesIO
        try:
            import pypdf
            reader = pypdf.PdfReader(BytesIO(pdf_bytes))
            texte_pages = []
            for page in reader.pages:
                texte_pages.append(page.extract_text() or "")
            texte = "\n".join(texte_pages)
            logger.success(f"PDF extrait : {len(texte)} caractères")
            return texte.strip()
        except ImportError:
            logger.warning("pypdf non disponible — tentative avec pdfplumber")

        # Fallback : pdfplumber
        import pdfplumber
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf_doc:
            texte = "\n".join(
                page.extract_text() or "" for page in pdf_doc.pages
            )
        return texte.strip()

    except Exception as e:
        logger.error(f"Erreur extraction texte PDF : {e}")
        return ""
