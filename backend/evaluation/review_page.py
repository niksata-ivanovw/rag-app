"""
evaluation/review_page.py

A local HTML page for reviewing generated questions by hand (step 4 in generate_testset.py).

  1. Build the page: every question in testset_raw*.jsonl that review.json hasn't dropped already, with
     the corrections in review.json applied, next to the passage it was written from.
  2. Open datasets/<dataset>/review.html in a browser and mark each question Keep, Fix or Drop. The
     choices are kept in that browser. "Save review" downloads review_<dataset>.json.
  3. Import that file: it is merged into review.json. Then run generate_testset.py --apply-review.

Usage (from backend/):
    .venv/bin/python evaluation/review_page.py --dataset bg_wiki
    .venv/bin/python evaluation/review_page.py --dataset bg_wiki --import-file ~/Downloads/review_bg_wiki.json
"""
import argparse
import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent

PAGE = """<!DOCTYPE html>
<html lang="bg"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Review: __DATASET__</title>
<style>
:root { color-scheme: light dark; --line: #8884; --soft: #8881; }
body { font: 16px/1.5 system-ui, sans-serif; margin: 0 auto; max-width: 820px; padding: 0 16px 80px; }
header { position: sticky; top: 0; background: Canvas; padding: 12px 0; border-bottom: 1px solid var(--line); z-index: 1;
  display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
#count { flex: 1; } label { white-space: nowrap; }
article { border: 1px solid var(--line); border-radius: 8px; padding: 14px 16px; margin: 16px 0; }
article.keep { border-color: #2a9d5c; } article.fix { border-color: #c98a00; } article.drop { border-color: #d04848; opacity: .65; }
.meta { font-size: 13px; opacity: .7; } .q { font-weight: 600; margin: 6px 0; } .a { margin: 0 0 8px; }
.context { white-space: pre-wrap; background: var(--soft); border-radius: 6px; padding: 10px; font-size: 14px;
  max-height: 220px; overflow: auto; } mark { background: #ffd54a88; color: inherit; }
button { font: inherit; padding: 6px 14px; border: 1px solid var(--line); border-radius: 6px; background: transparent;
  color: inherit; cursor: pointer; margin: 10px 6px 0 0; }
button.on { background: #3b6fd4; color: #fff; border-color: #3b6fd4; } header button { margin: 0; }
.edit { display: none; } .fix .edit { display: block; } textarea { width: 100%; box-sizing: border-box; font: inherit; margin-top: 8px; }
</style></head><body>
<header><span id="count"></span><label><input type="checkbox" id="open"> Only unreviewed</label>
<button id="save">Save review</button></header>
<p>Keep a question if it makes sense on its own, asks for one fact, and the answer matches the passage.
Choose Fix to edit the question or answer. Keys: K keep, F fix, D drop, for the question you're on.</p>
<main></main>
<script>
const DATA = __DATA__, KEY = "review-__DATASET__";
let state = {}; try { state = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) {}
const main = document.querySelector("main"), open_ = document.getElementById("open");
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text; return e; };
function store() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {} count(); }
function count() { const n = v => Object.values(state).filter(s => s.verdict === v).length;
  document.getElementById("count").textContent =
    `${n("keep") + n("fix") + n("drop")} of ${DATA.length} reviewed: ${n("keep")} keep, ${n("fix")} fix, ${n("drop")} drop`; }
function context(text, answer) { // marks the answer's numbers and longer words, to find the fact quickly
  const box = el("div", "context"), words = new Set((answer.match(/[\\p{L}\\p{N}]+/gu) || [])
    .filter(w => /\\d/.test(w) || (w.length > 4 && w[0] !== w[0].toLowerCase())));
  for (const part of text.split(/([\\p{L}\\p{N}]+)/u)) box.append(words.has(part) ? el("mark", "", part) : part);
  return box; }
DATA.forEach((row, i) => {
  const card = el("article"); card.tabIndex = 0;
  const set = v => { const s = state[row.id] = state[row.id] || {}; s.verdict = v;
    if (v === "fix") { s.question = q.value; s.answer = a.value; } show(); store(); };
  const show = () => { const v = (state[row.id] || {}).verdict; card.className = v || "";
    buttons.forEach(([b, name]) => b.classList.toggle("on", name === v)); };
  card.append(el("div", "meta", `${i + 1}. ${row.file} · ${row.id}${row.note ? " · " + row.note : ""}`),
    el("div", "q", row.question), el("div", "a", row.answer), context(row.context, row.answer));
  const buttons = [["Keep", "keep"], ["Fix", "fix"], ["Drop", "drop"]].map(([label, v]) => {
    const b = el("button", "", label); b.onclick = () => set(v); card.append(b); return [b, v]; });
  const edit = el("div", "edit"), saved = state[row.id] || {};
  const q = el("textarea"), a = el("textarea"); q.rows = a.rows = 2;
  q.value = saved.question || row.question; a.value = saved.answer || row.answer;
  q.oninput = a.oninput = () => set("fix"); edit.append(q, a); card.append(edit);
  card.onkeydown = e => { if (e.target.tagName === "TEXTAREA" || e.metaKey || e.ctrlKey) return;
    const v = { KeyK: "keep", KeyF: "fix", KeyD: "drop" }[e.code]; if (!v) return; e.preventDefault(); set(v);
    if (v === "fix") q.focus(); else { let n = card.nextElementSibling; while (n && n.hidden) n = n.nextElementSibling;
      if (n) { n.focus(); n.scrollIntoView({ block: "center" }); } } };
  main.append(card); show();
  const box = card.querySelector(".context"), hit = box.querySelector("mark");
  if (hit) box.scrollTop = hit.offsetTop - box.offsetTop - 60; });
open_.onchange = () => [...main.children].forEach((c, i) => c.hidden = open_.checked && !!(state[DATA[i].id] || {}).verdict);
document.getElementById("save").onclick = () => { const link = el("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(state, null, 1)], { type: "application/json" }));
  link.download = "review___DATASET__.json"; link.click(); };
count();
</script></body></html>
"""


def read_raw(folder: Path) -> list[dict]:
    return [json.loads(line) for path in sorted(folder.glob("testset_raw*.jsonl"))
            for line in path.read_text(encoding="utf-8").splitlines()]


def read_review(folder: Path) -> dict:
    path = folder / "review.json"
    review = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {"dropped": review.get("dropped", {}), "corrected": review.get("corrected", {})}


def build(folder: Path):
    review, rows = read_review(folder), []
    for r in read_raw(folder):
        if r["question_id"] in review["dropped"]:
            continue
        fixed = review["corrected"].get(r["question_id"], {})
        rows.append({
            "id": r["question_id"], "question": fixed.get("question", r["question"]),
            "answer": fixed.get("answer", r["answer"]), "file": ", ".join(fixed.get("gold_files", r["gold_files"])),
            "note": "already corrected once" if fixed else "", "context": "\n\n".join(r["reference_contexts"]),
        })
    # "<" is escaped so that no text in a question can end the script element
    data = json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")
    page = PAGE.replace("__DATASET__", folder.name).replace("__DATA__", data)
    (folder / "review.html").write_text(page, encoding="utf-8")
    print(f"{len(rows)} questions to review in {folder / 'review.html'}")


def import_review(folder: Path, file: Path):
    review, raw = read_review(folder), {r["question_id"]: r for r in read_raw(folder)}
    choices = json.loads(file.expanduser().read_text(encoding="utf-8"))
    unknown = set(choices) - set(raw)
    if unknown:
        raise SystemExit(f"{file} names questions that don't exist: {sorted(unknown)}")
    for question_id, choice in choices.items():
        if choice["verdict"] == "drop":
            review["dropped"][question_id] = "Dropped in the hand review."
            review["corrected"].pop(question_id, None)
        elif choice["verdict"] == "fix":
            old = review["corrected"].get(question_id, {})
            review["corrected"][question_id] = {**old, "question": choice["question"].strip(),
                                               "answer": choice["answer"].strip(), "reason": "Corrected in the hand review."}
    left = sorted(set(raw) - set(choices) - set(review["dropped"]))
    (folder / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(choices)} choices merged into review.json. Not reviewed: {len(left)} {left}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="bg_wiki", help="folder under evaluation/datasets/")
    parser.add_argument("--import-file", type=Path, help="the file that 'Save review' downloaded")
    args = parser.parse_args()
    folder = EVAL_DIR / "datasets" / args.dataset
    if args.import_file:
        import_review(folder, args.import_file)
    else:
        build(folder)


if __name__ == "__main__":
    main()
