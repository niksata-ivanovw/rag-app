"""
scripts/build_bg_wikipedia_docs.py - adds Bulgarian Wikipedia articles to eval_documents/bg/.

Why: with only seven very different documents, every BG question found its gold file in the top 3
(retrieval_hit_at_k = 1.0), so the metric could not show any change. These articles make the corpus
larger and harder:
  * GOLD articles get their own questions (generate_testset.py --only "Уикипедия" --tag wiki).
  * DISTRACTOR articles get no questions. Several are about the same authors as the essays already in
    the corpus (Dubarova, Fotev, Debelyanov, ...), so a search has to pick the right document among
    documents on the same topic.

Each article becomes a .docx with a "Title" paragraph and Heading 1/2 paragraphs for its sections, so
the chunker sees the same structure as in the essays. Reference sections (sources, links, notes) are
left out. Text: Bulgarian Wikipedia, CC BY-SA 4.0 (https://bg.wikipedia.org).

Usage (from backend/; needs internet, no Ollama):
    .venv/bin/python scripts/build_bg_wikipedia_docs.py
"""
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from docx import Document

OUT_DIR = Path(__file__).resolve().parent.parent / "eval_documents" / "bg"
PREFIX = "Уикипедия - "

GOLD = [
    "Никола Вапцаров", "Атанас Далчев", "Елин Пелин", "Христо Ботев",
    "Иван Вазов", "Пейо Яворов", "Христо Смирненски", "Йордан Йовков",
]
DISTRACTORS = [
    "Петя Дубарова", "Христо Фотев", "Димчо Дебелянов", "Елисавета Багряна", "Гео Милев",
    "Пенчо Славейков", "Алеко Константинов", "Дора Габе", "Николай Лилиев", "Ред Бул Еър Рейс",
]

SKIP_SECTIONS = {
    "източници", "бележки", "външни препратки", "литература", "вижте също", "библиография",
    "допълнителна литература", "галерия", "цитирани източници", "библиография (избрано)",
}
API = "https://bg.wikipedia.org/w/api.php"
USER_AGENT = "rag-app-eval-builder/0.1 (local evaluation corpus)"


def fetch(title: str) -> tuple[str, str]:
    query = urllib.parse.urlencode({
        "action": "query", "prop": "extracts", "explaintext": 1, "exsectionformat": "wiki",
        "titles": title, "format": "json", "redirects": 1,
    })
    request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": USER_AGENT})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                page = next(iter(json.load(response)["query"]["pages"].values()))
            if "missing" in page:
                raise SystemExit(f"No article {title!r}")
            return page["title"], page["extract"]
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 5:
                raise
            time.sleep(10 * (attempt + 1))  # rate limited
    raise AssertionError


def clean(text: str) -> str:
    """Drops the stress marks Wikipedia puts on names ("Хрѝсто Бо̀тев"); ordinary documents have none."""
    text = unicodedata.normalize("NFD", text).replace("\u0300", "").replace("\u0301", "")
    return unicodedata.normalize("NFC", text).replace("ѝ", "и").replace("Ѝ", "И")


def to_docx(title: str, text: str, path: Path) -> int:
    text = clean(text)
    doc = Document()
    doc.add_paragraph(title, style="Title")
    skipping, chars = False, 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        heading = re.fullmatch(r"(={2,})\s*(.*?)\s*\1", line)
        if heading:
            level = len(heading.group(1)) - 1  # "== x ==" -> 1
            name = heading.group(2)
            if level == 1:
                skipping = name.lower() in SKIP_SECTIONS
            if not skipping and name:
                doc.add_paragraph(name, style=f"Heading {min(level, 3)}")
            continue
        if not skipping:
            doc.add_paragraph(line)
            chars += len(line)
    doc.save(path)
    return chars


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for role, titles in (("gold", GOLD), ("distractor", DISTRACTORS)):
        for title in titles:
            path = OUT_DIR / f"{PREFIX}{title}.docx"
            if path.exists():
                print(f"exists      {path.name}")
                continue
            real_title, text = fetch(title)
            chars = to_docx(real_title, text, path)
            print(f"{role:<11} {chars:>6} chars  {path.name}", flush=True)
            time.sleep(3)  # be gentle with the API
    return 0


if __name__ == "__main__":
    sys.exit(main())
