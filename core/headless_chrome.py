"""Chrome sans interface, pour tester un script dans un vrai navigateur (#519).

Le front n'a pas de Node : un script se teste en chargeant une page locale dans Chrome
(`--headless --dump-dom`), qui écrit ses résultats dans la page ; le test lit le DOM
obtenu. Comme le validateur HTML, ce test est ignoré si Chrome n'est pas installé ;
le runner `ubuntu-latest` de la CI l'a. La page est écrite par le test et n'a aucune
ressource extérieure.
"""

import shutil
import subprocess
import tempfile
from pathlib import Path

CANDIDATES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")


def binary() -> str | None:
    return next(filter(None, map(shutil.which, CANDIDATES)), None)


def is_available() -> bool:
    return binary() is not None


def _dump(target: str, directory: Path, timeout: int, budget_ms: int | None) -> str:
    chrome = binary()
    if chrome is None:
        raise RuntimeError("Chrome introuvable.")
    options = [f"--virtual-time-budget={budget_ms}"] if budget_ms else []
    result = subprocess.run(
        [
            chrome,
            "--headless=new",
            # Page écrite par le test ; le bac à sable de Chrome ne démarre pas
            # toujours en CI (espaces de noms restreints).
            "--no-sandbox",
            "--disable-gpu",
            "--no-first-run",
            f"--user-data-dir={directory / 'profile'}",
            *options,
            "--dump-dom",
            target,
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    return result.stdout


def dump_dom(html: str, timeout: int = 60) -> str:
    """Le DOM de la page `html` une fois ses scripts exécutés."""
    with tempfile.TemporaryDirectory() as directory:
        page = Path(directory) / "page.html"
        page.write_text(html, encoding="utf-8")
        return _dump(page.as_uri(), Path(directory), timeout, None)


def dump_url(url: str, timeout: int = 60, budget_ms: int = 10000) -> str:
    """Le DOM de la page à `url`, servie par le serveur de test (#521) : des modules ES
    ne se chargent pas depuis `file://`. `budget_ms` laisse aux scripts asynchrones le
    temps de finir."""
    with tempfile.TemporaryDirectory() as directory:
        return _dump(url, Path(directory), timeout, budget_ms)
