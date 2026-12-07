# Retrieval and evaluation changes (branch `feat/eval-retrieval-improvements`)

This explains what changed in the RAG app, why, and what the new code looks like. The branch sits on top of
your e5-large work (`feat/e5-large-embeddings`, committed as `d68bdab`). `main` is untouched and nothing is pushed.

| Commit | What it does |
|---|---|
| `2e4540a` | Bigger Bulgarian eval set: Wikipedia articles, an 8k-context question generator |
| `49af688` | Chunking: 15% overlap and a `title > section` header on every chunk |
| `86acf1a` | Reranker (`bge-reranker-v2-m3`): fetch 8 candidates, keep the best 4 |

## Results in one table

All numbers come from the local judge (`gemma4:12b`). `hit` = a gold file was among the retrieved chunks.

| | Run 1: baseline, top 3 | Run 2: + overlap and title header | Run 3: + reranker (8 -> 4) |
|---|---|---|---|
| **Bulgarian (92 q)** correctness | 0.61 | 0.88 | 0.96 |
| faithfulness | 0.88 | 0.88 | 0.95 |
| context precision | 0.60 | 0.84 | 0.94 |
| retrieval hit | 0.72 | 1.00 | 1.00 |
| **English (63 q)** correctness | 0.98 | 1.00 | 0.98 |
| faithfulness | 0.95 | 0.94 | 0.95 |
| context precision | 0.95 | 0.96 | 0.99 |

English run 1 is your earlier Dec 4 run. English was already near the ceiling, so its differences are noise.
With 92 questions one standard error is about 4 to 5 points, so only the big Bulgarian steps are clearly real.

---

## 1. A harder Bulgarian eval set (`2e4540a`)

**Problem.** With 7 very different documents and 26 questions, retrieval hit@3 was 1.0 on every run. A metric
that can't go down can't show an improvement.

**Fix.** `scripts/build_bg_wikipedia_docs.py` downloads Bulgarian Wikipedia articles and writes them as `.docx`
files with a `Title` paragraph and `Heading` paragraphs, so the chunker sees the same structure as in the essays:

- 8 **gold** articles get questions (Vaptsarov, Dalchev, Elin Pelin, Botev, Vazov, Yavorov, Smirnenski, Yovkov).
- 10 **distractor** articles get no questions. Several are about the same poets as the essays (Dubarova, Fotev,
  Debelyanov, ...), so retrieval has to pick the right document among documents on one topic.

Wikipedia marks stress on names ("Хрѝсто Бо̀тев"). Ordinary documents don't have that, so it is removed:

```python
def clean(text: str) -> str:
    """Drops the stress marks Wikipedia puts on names ("Хрѝсто Бо̀тев"); ordinary documents have none."""
    text = unicodedata.normalize("NFD", text).replace("̀", "").replace("́", "")
    return unicodedata.normalize("NFC", text).replace("ѝ", "и").replace("Ѝ", "И")
```

**Question generation at 8k context.** The Wikipedia articles are up to 32 000 characters, too long for an 8k
model context if Ragas reads a whole document. `generate_testset.py --chunked` splits each article along its
headings into passages of at most 2 500 characters and only asks single-hop questions about one passage each:

```python
CHUNKED_CONTEXT_WINDOW = 8192
CHUNKED_PASSAGE_CHARS = 2500

def passages(path: Path) -> list[str]:
    """Splits one document into passages along its headings, each at most CHUNKED_PASSAGE_CHARS long.
    The section's heading starts each passage, so a question can name what the passage is about."""
    ...
```

```bash
.venv/bin/python evaluation/generate_testset.py --dataset bg --size 75 --tag wiki --chunked \
    --only "Уикипедия - Никола Вапцаров|Уикипедия - Атанас Далчев|..."
```

Ragas wrote 74 questions. I read every one against its article. 8 were dropped (nonsense, two questions in one,
a statement instead of a question) and 20 were corrected (cut-off answers, a question that didn't name the author,
a wrong answer such as the poem "Юноша" placed in the wrong town). Every decision is recorded with a reason in
`evaluation/datasets/bg/review.json`. Result: 92 reviewed Bulgarian questions.

---

## 2. Chunks that carry their context (`49af688`)

**Problem.** A chunk like "Роден е на 6 януари 1848 година в Калофер..." doesn't say whose birth it is. The
vector (and the LLM) had to guess from the question. A fact cut by a chunk border was also lost in half.

**Fix, part 1: overlap.** Each chunk repeats the end of the previous chunk of the *same section*, using whole
sentences where they fit:

```python
def overlap_tail(units: list[Unit], budget: int) -> str:
    """The end of a chunk, at most `budget` characters, to repeat at the start of the next one.
    Whole sentences when they fit; otherwise the end of the last sentence, cut at a word boundary."""
    if budget <= 0 or not units:
        return ""
    taken, size = [], 0
    for u in reversed(units):
        if size + len(u.text) + bool(taken) > budget:
            break
        taken.insert(0, u.text)
        size += len(u.text) + 1
    if taken:
        return " ".join(taken)
    last = units[-1].text
    cut = last[len(last) - budget:]
    cut = cut.split(" ", 1)[1] if " " in cut else cut  # don't start in the middle of a word
    return f"…{cut}" if cut else ""
```

The budget is `overlap_ratio` times the length of the previous chunk. If a whole sentence doesn't fit, a word-aligned
fragment with a leading `…` is used. Because the budget is a maximum, the real overlap is smaller (about 8% of the
overlapping chunks' length on the eval corpora), and a section's first chunk has none.

**Fix, part 2: title header.** The first line of every chunk is now `document title > section`. It is stored in the
chunk, so the embedding, the reranker and the LLM all see it:

```python
ctx = " > ".join(x for x in (title, s.label) if x)
if title_header and ctx:
    content = f"{ctx}\n{text}"
    embed_text = content  # the header is already in it
else:
    content = text
    embed_text = f"{ctx}\n{content}" if ctx else content
```

A paragraph styled `Title` is now preferred as the document title:

```python
def document_title(blocks: list[Block], file_name: str) -> str:
    styled = next((t for k, t, style in blocks[:3] if k == "para" and style.lower().startswith(("title", "заглавие"))), "")
    return (styled or next((t for k, t, _ in blocks if k == "para" and len(t) >= 15), file_name))[:100]
```

What a chunk looks like now (Botev article):

```
Христо Ботев > Детство
Роден е на 6 януари 1848 година (25 декември 1847 година стар стил) в Калофер, в семейството на даскал Ботьо Петков ...
```

**One place for the settings.** `ingestion_service.py` holds them, and `run_baseline.py` logs them as MLflow
params, so a run can never silently disagree with the stored chunks:

```python
CHUNK_SETTINGS = {
    "percentile": 90,
    "min_chars": 300,
    "max_chars": 1200,
    "overlap_ratio": 0.15,
    "title_header": True,
}
# in _parse_and_embed:
chunks = chunk_blocks(blocks, self.embed_model.get_text_embedding_batch, file_name=filename, **CHUNK_SETTINGS)
```

**You must re-ingest existing documents** to get this: `python scripts/reingest.py` (stop the API first). I did it for
both eval accounts only.

**Why it helped so much (0.61 -> 0.88 correctness in Bulgarian).** Most Wikipedia questions name a person, and the
header now puts that name into every chunk of that person's article. That is a real benefit for questions that name
their subject, but real users won't always do that, so I'd expect a smaller gain on your own documents.

---

## 3. Reranking (`86acf1a`)

**Idea.** The vector search compares a question vector with chunk vectors that were computed without the question,
so it ranks roughly. A cross-encoder reads the question and one chunk *together* and ranks much better, but is too
slow for every chunk. So: fetch more candidates (8), let the cross-encoder pick the best 4.

New file `app/services/reranker.py`:

```python
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
RERANK_CANDIDATES = 8   # how many chunks the vector search fetches for the reranker to choose from

class Reranker:
    def __init__(self, model_name: str = RERANK_MODEL):
        device = _device()   # cuda, mps or cpu
        self.model = CrossEncoder(model_name, max_length=512, device=device,
                                  model_kwargs={"dtype": torch.float16} if device != "cpu" else {})

    def rerank(self, question, sources, top_n):
        with _lock:   # one call at a time, like the embedding model
            scores = self.model.predict([(question, s.content) for s in sources], batch_size=8)
        ranked = sorted(zip(sources, scores), key=lambda p: float(p[1]), reverse=True)[:top_n]
        for source, score in ranked:
            source.metadata = {**source.metadata, "rerank_score": round(float(score), 4)}
        return [s for s, _ in ranked]
```

A quick check ("Кога е роден Христо Ботев?") gave 0.9985 to the sentence with the birth date and 0.0004 to a
sentence about his death. The model is about 1.2 GB in half precision.

**Wiring.** `PgVectorRetriever` takes an optional reranker. Without one it behaves exactly as before:

```python
def _retrieve(self, query_bundle):
    sources = self._service.search(
        query_bundle.query_str, user_id=self._user_id,
        top_k=self._candidates if self._reranker else self._top_k,
        document_ids=self._document_ids,
    )
    if self._reranker:
        sources = self._reranker.rerank(query_bundle.query_str, sources, self._top_k)
```

The app loads it once at startup and hands it to the query routes. Set `RERANK_ENABLED=0` to turn it off:

```python
rerank = os.environ.get("RERANK_ENABLED", "1").strip().lower() not in ("0", "false", "no")
app.state.reranker = build_reranker() if rerank else None
```

`top_k` now means "chunks the LLM gets" and defaults to 4 (the API schema and the frontend both changed from 3 to 4).

---

## 4. Evaluation changes

`run_baseline.py` can now run the same pipeline as the app:

```bash
.venv/bin/python evaluation/run_baseline.py --dataset bg --rerank --top-k 4 --candidates 8 --label run3-rerank
```

- `--rerank`, `--candidates` and `--label` are new. The label is appended to the MLflow run name.
- MLflow now logs `reranker`, `retrieval_candidates` and every `CHUNK_SETTINGS` value, so runs are comparable.
- The judge stays `gemma4:12b` and the generator `qwen3.5:9b`, as before. They are never loaded together.

## 5. Things to know

- **Judge reliability.** On your 30 hand-labelled rows the judge agreed on correctness 26 times, and on faithfulness
  22 of 28 times. Every faithfulness disagreement was the judge being too harsh, so faithfulness is probably a bit
  understated.
- **Hit rate is saturated again** after run 2 (1.00 at k=3 on 92 questions). To keep the eval able to show retrieval
  changes, the next step would be questions that don't name the author, or more near-duplicate distractors.
- **Datasets are local only.** `eval_documents/` and `evaluation/datasets/` are gitignored. `build_bg_wikipedia_docs.py`
  recreates the documents, but Ragas gives different questions each time, so back up `questions.jsonl`.
- **Memory on the PC (RTX 5060 Ti, 16 GB).** The app now holds the e5 embedder (~1.1 GB), the reranker (~1.2 GB) and
  the qwen3.5:9b generator (~7.6 GB in Ollama), which is about 10 GB. I only measured on the Mac, so check
  `nvidia-smi` on the PC before relying on the 14 GB budget.
