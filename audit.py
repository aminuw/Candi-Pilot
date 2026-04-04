import sys, pathlib, py_compile, tomllib

root = pathlib.Path(".")
print("=== AUDIT AUTO-AFRIT ===\n")

# 1. Fichiers
print("[1] FICHIERS REQUIS")
fichiers = [
    "app.py", "requirements.txt", "AGENTS.md", ".gitignore", "generer_token.py",
    "core/__init__.py", "core/brain.py", "core/scraper.py",
    "core/google_api.py", "core/pdf_engine.py", "core/session_manager.py",
    "assets/prompts/extract_cv.txt", "assets/prompts/score_job.txt",
    "assets/prompts/rewrite_doc.txt", ".streamlit/secrets.toml",
]
for f in fichiers:
    ok = (root / f).exists()
    print(f"  {'OK  ' if ok else 'MANQUE'} {f}")

# 2. Imports
print("\n[2] PACKAGES PYTHON")
packages = [
    ("streamlit",   "streamlit"),
    ("groq",        "groq"),
    ("google-genai","google.genai"),
    ("loguru",      "loguru"),
    ("pydantic",    "pydantic"),
    ("tenacity",    "tenacity"),
    ("httpx",       "httpx"),
    ("fpdf2",       "fpdf"),
    ("pypdf",       "pypdf"),
    ("trafilatura", "trafilatura"),
    ("playwright",  "playwright"),
]
for label, mod in packages:
    try:
        __import__(mod)
        print(f"  OK   {label}")
    except ImportError:
        print(f"  MANQUE {label}")

# 3. Syntaxe
print("\n[3] SYNTAXE MODULES")
mods = [
    "core/brain.py", "core/scraper.py", "core/google_api.py",
    "core/pdf_engine.py", "core/session_manager.py", "app.py",
]
for m in mods:
    try:
        py_compile.compile(m, doraise=True)
        print(f"  OK   {m}")
    except py_compile.PyCompileError as e:
        print(f"  ERR  {m}: {str(e)[:100]}")

# 4. Prompts
print("\n[4] PROMPTS IA")
for p in ["extract_cv.txt", "score_job.txt", "rewrite_doc.txt"]:
    chemin = root / "assets" / "prompts" / p
    txt = chemin.read_text(encoding="utf-8") if chemin.exists() else ""
    etat = "OK  " if len(txt) > 50 else "VIDE"
    print(f"  {etat} {p} ({len(txt)} chars)")

# 5. Secrets
print("\n[5] SECRETS.TOML")
with open(".streamlit/secrets.toml", "rb") as f:
    s = tomllib.load(f)
keys = {
    "GROQ_API_KEY":              s.get("GROQ_API_KEY", ""),
    "GEMINI_API_KEY":            s.get("GEMINI_API_KEY", ""),
    "ADZUNA_APP_ID":             s.get("ADZUNA_APP_ID", ""),
    "FRANCE_TRAVAIL_CLIENT_ID":  s.get("FRANCE_TRAVAIL_CLIENT_ID", ""),
    "google_oauth.refresh_token": s.get("google_oauth", {}).get("refresh_token", ""),
}
for k, v in keys.items():
    ok = bool(v) and "VOTRE" not in v and len(v) > 5
    print(f"  {'OK  ' if ok else 'TODO'} {k}: {v[:30]}...")

print("\n=== FIN AUDIT ===")
