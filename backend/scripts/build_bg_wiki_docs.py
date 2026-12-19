"""
scripts/build_bg_wiki_docs.py - builds eval_documents/bg_wiki/ from Bulgarian Wikipedia articles.

The "bg" set is almost only about Bulgarian writers. This one covers many topics (history, towns, nature,
technology, space, art, film, sport, economy), with several articles per topic, so a search has to pick
the right document among similar ones. Mostly lesser-known subjects: the answer model may know the
famous ones from its training, and then a correct answer says nothing about retrieval.

Source: the Wikipedia dump on Hugging Face (wikimedia/wikipedia, 20231101.bg, first of three files,
about 225 MB, downloaded once into the Hugging Face cache). Text: Bulgarian Wikipedia, CC BY-SA 4.0.

Each article becomes a .docx with a "Title" paragraph and "Heading 1" paragraphs. The dump is plain text
without heading marks, so headings are recognised by their shape (heading_of). Everything from the first
reference section on (sources, links, category names) is left out.

Usage (from backend/; needs internet the first time, no Ollama):
    .venv/bin/python scripts/build_bg_wiki_docs.py
    .venv/bin/python scripts/build_bg_wiki_docs.py --parquet path/to/train-00000-of-00003.parquet
"""
import argparse
import re
import sys
import unicodedata
from pathlib import Path

import pyarrow.parquet as pq
from docx import Document

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "eval_documents" / "bg_wiki"
DUMP_REPO = "wikimedia/wikipedia"
DUMP_FILE = "20231101.bg/train-00000-of-00003.parquet"
MIN_CHARS = 1500  # shorter articles are stubs

ARTICLES = {
    "история": [
        "Битка при Горни Дъбник", "Въстание на Ивайло", "Рачо Петров", "Георги Миркович", "Петър Парчевич",
        "Паметник на свободата (Шипка)", "Йоан I Цимиски", "Мануил I Комнин", "Теодор I Ласкарис",
        "Виенски конгрес", "Пожар в Райхстага", "Обсада на Тобрук", "Битка при Адрианопол (378)",
        "Тевтонски орден", "Хелмут фон Молтке Старши", "Франсоа Томбалбайе",
    ],
    "селища": [
        "Тетевен", "Златоград", "Ивайловград", "Козлодуй", "Белово", "Крамолин", "Долна Бешовица",
        "Слънчев бряг",
    ],
    "география": [
        "Кергелен", "Елбрус", "Рувензори", "Остров Принц Едуард", "Жълто море", "Ел Ниньо",
    ],
    "природа и медицина": [
        "Тигрова акула", "Сурикат", "Коала", "Египетски лешояд", "Лимон", "Африканска чума по конете",
        "Хиалуронова киселина", "Амиотрофична латерална склероза",
    ],
    "космос и техника": [
        "Аполо 14", "Скайлаб", "Клайд Томбо", "Герман Титов", "Мясишчев ВМ-Т Атлант", "UH-60", "Ла-5",
        "Т-40 (танк)", "USB", "Token Ring", "Транссибирска магистрала",
    ],
    "изкуство и култура": [
        "Нойшванщайн", "Солсбърийска катедрала", "Казанлъшка гробница", "Кукленски манастир", "Ханс Мемлинг",
        "Данте Габриел Росети", "Фриденсрайх Хундертвасер", "Руслан Райчев", "Емерсън, Лейк енд Палмър",
        "Осъдени души (филм)", "Болеслав Прус", "Анжел Вагенщайн", "Волапюк",
    ],
    "спорт": ["Дан Колов", "Христо Бонев", "Олд Трафорд", "Лоренцо Бандини"],
    "икономика": ["Келтски тигър", "Хонда", "Банка ДСК", "Висше транспортно училище"],
}

# Reference sections come last in an article; the dump puts the category names after them.
END_SECTIONS = {
    "източници", "източници и бележки", "бележки", "бележки и източници", "външни препратки", "литература",
    "вижте също", "допълнителна литература", "цитирани източници", "използвана литература", "галерия",
    "препратки", "библиография",
}


def heading_of(line: str, previous: str) -> str | None:
    """A heading is a short line after an empty one, with no list indent and no sentence punctuation."""
    text = line.strip()
    if previous.strip() or not text or line[0] in " *\xa0" or len(text) > 80 or text[-1] in ".!?:;,…":
        return None
    return text


def to_blocks(text: str) -> list[tuple[str, str]]:
    """(style, text) for every paragraph up to the first reference section."""
    blocks, previous = [], "start"  # the first line is the introduction, never a heading
    for line in text.split("\n"):
        heading = heading_of(line, previous)
        previous = line
        if heading and heading.lower() in END_SECTIONS:
            break
        if line.strip():
            blocks.append(("Heading 1" if heading else "Normal", line.strip()))
    # A heading followed by another heading or by nothing had only a table or images under it
    return [b for i, b in enumerate(blocks)
            if b[0] == "Normal" or (i + 1 < len(blocks) and blocks[i + 1][0] == "Normal")]


def clean(text: str) -> str:
    """Drops the stress marks on names ("Хрѝсто Бо̀тев"); ordinary documents have none."""
    text = re.sub("[\u0300\u0301]", "", unicodedata.normalize("NFD", text))
    return unicodedata.normalize("NFC", text).replace("\xa0", " ")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parquet", help="a local copy of the dump file")
    path = parser.parse_args().parquet
    if not path:
        from huggingface_hub import hf_hub_download
        path = hf_hub_download(DUMP_REPO, DUMP_FILE, repo_type="dataset")

    wanted = {title: topic for topic, titles in ARTICLES.items() for title in titles}
    table = pq.read_table(path, columns=["title", "text"], filters=[("title", "in", list(wanted))])
    texts = {row["title"]: row["text"] for row in table.to_pylist()}
    missing = sorted(set(wanted) - set(texts))
    if missing:
        raise SystemExit(f"Not in {DUMP_FILE}: {missing}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    total = 0
    for title, topic in wanted.items():
        blocks = to_blocks(clean(texts[title]))
        chars = sum(len(text) for style, text in blocks if style == "Normal")
        if chars < MIN_CHARS:
            raise SystemExit(f"{title}: only {chars} characters of text")
        doc = Document()
        doc.add_paragraph(title, style="Title")
        for style, text in blocks:
            doc.add_paragraph(text, style=style)
        doc.save(OUT_DIR / f"{title}.docx")
        total += chars
        print(f"{chars:>6} chars  {sum(s != 'Normal' for s, _ in blocks):>2} headings  {topic:<20} {title}")
    print(f"{len(wanted)} articles, {total} characters in {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
