import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Redirect stderr to a file so we can see logs
original_stderr = sys.stderr
sys.stderr = open("test.log", "w", encoding="utf-8")

from core.scraper import scraper_sync

try:
    url = "https://joinus.canalplus.com/job/Puteaux-ALTERNANCE-DEVELOPPEUR-DEVELOPPEUSE-FRONT-REACT_JS-%28FHX%29/1356330957/"
    print("Lancement du scraper...", file=original_stderr)
    contenu = scraper_sync(url)

    with open("output_test.txt", "w", encoding="utf-8") as f:
        if contenu:
            f.write(f"SUCCÈS : {len(contenu)} caractères extraits.\n")
            f.write("Début du contenu :\n")
            f.write(contenu[:500])
        else:
            f.write("ÉCHEC : Le scraper n'a rien retourné (retour vide ou erreur).\n")
    print("Done.", file=original_stderr)
finally:
    sys.stderr.close()
    sys.stderr = original_stderr
