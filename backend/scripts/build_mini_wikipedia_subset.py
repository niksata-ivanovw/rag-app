import json
import random
import shutil
from pathlib import Path

from datasets import load_dataset
from docx import Document

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "eval_documents" / "mini_wikipedia"
QA_DIR = ROOT / "evaluation" / "datasets" / "mini_wikipedia"
SAMPLE_SIZE = 75
SEED = 42

# Substring matching only proposes a gold link. All 75 sampled questions were then read against their
# passages, and the defects found are corrected below. One rule set was applied to every question,
# whether or not an earlier evaluation run had passed it. The corrections run after sampling, so the
# sample and the documents stay the same; a dropped question's document stays in the collection.

# Dropped: the question doesn't name the person, place or thing its reference answer is about, so a
# search over many documents can't know what is being asked.
DROPPED_QUESTIONS = {
    140: "'him' is not named",
    154: "no subject: 'What happened from 1730 to 1744?'",
    155: "no subject: 'What happened in 1745?'",
    182: "the animal is not named",
    290: "no country named; the linked passage is also wrong (it only matched 'ethnic Chinese.')",
    340: "no subject: 'What happened in 1867?'",
    514: "no place named",
    750: "no subject: 'What happened in 1896?'",
    979: "'the creatures' are not named",
    1466: "no place named, and the reference is one statistic about Singapore",
    1566: "'the largest species' of what? (1516 asks the same and names turtles)",
    1659: "the reference is about Uruguay, which the question doesn't name",
}

# Corrected: the gold link is right, but the question text or the reference answer is not.
# question_id: (field, original text, corrected text)
CORRECTIONS = {
    # Stray text from the source dataset
    1437: ("question", "When is the first record of S08_settlement in Singapore?",
           "When is the first record of settlement in Singapore?"),
    # The passage names three such species, so the reference must not accept only one
    347: ("answer", "the smew", "The smew, the goosander or a merganser (naming any one of them is correct)"),
    # By the passage, the tail and forelimbs hold the weight while the hind feet are brought forward
    939: ("answer", "its hind feet",
          "Its tail and two forelimbs, which form a tripod while the hind feet are raised forward"),
}


def apply_corrections(rows):
    """Drops and corrects questions. Fails if the sample no longer matches what was reviewed."""
    by_id = {row["question_id"]: row for row in rows}
    unknown = (set(DROPPED_QUESTIONS) | set(CORRECTIONS)) - set(by_id)
    if unknown:
        raise SystemExit(f"Reviewed question ids are not in the sample: {sorted(unknown)}")
    for question_id, (field, original, corrected) in CORRECTIONS.items():
        found = by_id[question_id][field].strip()
        if found != original:
            raise SystemExit(f"Question {question_id}: expected {field} {original!r}, found {found!r}")
        by_id[question_id][field] = corrected
    return [row for row in rows if row["question_id"] not in DROPPED_QUESTIONS]


def main():
    corpus = load_dataset("rag-datasets/rag-mini-wikipedia", "text-corpus", split="passages")
    qa = load_dataset("rag-datasets/rag-mini-wikipedia", "question-answer", split="test")
    passages = {row["id"]: row["passage"] for row in corpus}

    # Gold link: the answer must appear in exactly one passage. Yes/no answers have no link.
    candidates = []
    for q in qa:
        answer = q["answer"].strip()
        if answer.lower() in ("yes", "no"):
            continue
        hits = [pid for pid, text in passages.items() if answer.lower() in text.lower()]
        if len(hits) == 1:
            candidates.append((q, hits[0]))
    print(f"{len(candidates)} questions have an unambiguous gold passage")

    selected = random.Random(SEED).sample(candidates, min(SAMPLE_SIZE, len(candidates)))

    if DOCS_DIR.exists():
        shutil.rmtree(DOCS_DIR)  # stale files would otherwise be ingested
    DOCS_DIR.mkdir(parents=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    file_for_passage = {}
    for _, pid in selected:
        if pid not in file_for_passage:
            name = f"passage_{pid:05d}.docx"
            doc = Document()
            doc.add_paragraph(passages[pid])
            doc.save(DOCS_DIR / name)
            file_for_passage[pid] = name

    rows = apply_corrections([
        {"question_id": q["id"], "question": q["question"],
         "answer": q["answer"], "gold_file": file_for_passage[pid]}
        for q, pid in selected
    ])
    with open(QA_DIR / "questions.jsonl", "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Wrote {len(file_for_passage)} .docx files and {len(rows)} questions "
          f"({len(DROPPED_QUESTIONS)} dropped, {len(CORRECTIONS)} corrected)")


if __name__ == "__main__":
    main()