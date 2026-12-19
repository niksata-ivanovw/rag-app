"""
evaluation/generate_testset.py

Generates a synthetic test set with Ragas from the documents in eval_documents/<dataset>/. Everything
it writes goes to evaluation/datasets/<dataset>/.

  1. Each .docx/.pdf becomes one LlamaIndex Document. The text comes from the app's own parser, so
     Ragas only sees text that the app can also ingest and retrieve.
  2. Ragas builds a knowledge graph from the documents and writes questions with reference answers,
     using the local Ollama models (nothing leaves this machine).
  3. Every generated sample goes to testset_raw.jsonl. It is NOT the test set yet.
     Ragas may write nothing about a document that differs a lot from the others. --only and --tag
     generate more samples from one file, into testset_raw_<tag>.jsonl.
  4. After the samples are reviewed, --apply-review writes questions.jsonl (what run_baseline.py reads)
     from every testset_raw*.jsonl and review.json:
       {"dropped": {"<question_id>": "reason"},
        "corrected": {"<question_id>": {"question": "...", "answer": "...", "gold_files": [...],
                                        "reason": "..."}}}

The LLM output differs between runs, so keep testset_raw.jsonl: rerunning step 2 gives other questions.

--chunked (used for the Wikipedia articles, which are up to 32 000 characters): the documents are split
here into passages of at most CHUNKED_PASSAGE_CHARS along their headings, and Ragas only extracts
entities from those passages and writes single-hop questions about one passage each. Ragas never sees a
whole document, so the model's context stays at CHUNKED_CONTEXT_WINDOW (8k) tokens.

Usage (from backend/; needs Ollama):
    .venv/bin/python evaluation/generate_testset.py --dataset bg --size 34
    .venv/bin/python evaluation/generate_testset.py --dataset bg --size 6 --only РЕГЛАМЕНТ --tag pdf
    .venv/bin/python evaluation/generate_testset.py --dataset bg --size 75 --tag wiki --chunked \\
        --only "Уикипедия - Никола Вапцаров|Уикипедия - Атанас Далчев|Уикипедия - Елин Пелин|..."
    .venv/bin/python evaluation/generate_testset.py --dataset bg_wiki --size 140 --chunked --per-document 2
    .venv/bin/python evaluation/generate_testset.py --dataset bg --apply-review
"""
import argparse
import json
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")  # no usage telemetry; set before ragas is imported

EVAL_DIR = Path(__file__).resolve().parent
ROOT = EVAL_DIR.parent
sys.path.insert(0, str(ROOT))

from llama_index.core import Document

from app.services.parsers import SUPPORTED, read_blocks

LLM_MODEL = "qwen3.5:9b"
OLLAMA_URL = "http://localhost:11434"
# Must hold a whole document plus the prompt (the longest document here is about 16 000 characters)
CONTEXT_WINDOW = 16384
MAX_REPLY_TOKENS = 4096
SEED = 42
# --chunked mode: a passage plus Ragas's longest prompt fits comfortably in 8k tokens
CHUNKED_CONTEXT_WINDOW = 8192
CHUNKED_PASSAGE_CHARS = 2500
CHUNKED_MIN_PASSAGE_CHARS = 400
# Who asks the questions. Ragas would otherwise make these up from document summaries, which
# --chunked mode doesn't build.
PERSONAS = [
    ("Ученик", "Ученик в гимназията, който се подготвя за матура по българска литература."),
    ("Учител", "Учител по литература, който подготвя урок за живота и творчеството на български писатели."),
    ("Читател", "Любител на българската история и литература, който иска да провери конкретни факти."),
]

# Added by Ragas to every question-writing prompt. In Bulgarian: write everything in Bulgarian; the
# question must be understandable on its own and name the work, author, character or event it is about;
# don't refer to "the text" or "the document"; answer briefly, in one or two sentences with the key fact.
LLM_CONTEXT = (
    "Напиши въпроса и отговора изцяло на български език. "
    "Въпросът трябва да е разбираем сам по себе си: назови конкретното произведение, автор, герой или "
    "събитие, за което се отнася. Не използвай изрази като „в текста“, „в контекста“ или „в документа“. "
    "Отговорът трябва да е кратък: едно или две изречения само с ключовия факт."
)


# bg_wiki covers many topics, so it needs general readers, and questions about one checkable fact: the
# answer model knows a lot of Wikipedia in general terms, but seldom an exact year, number or name.
# In Bulgarian: ask one question about one concrete fact from the text (a date, year, number, name or
# place); name the subject; no "in the text"; the answer is one short sentence.
WIKI_PERSONAS = [
    ("Ученик", "Ученик, който подготвя доклад и търси точни факти: дати, числа, имена."),
    ("Журналист", "Журналист, който проверява конкретни факти, преди да ги публикува."),
    ("Любознателен читател", "Читател, който иска бърз и точен отговор на конкретен въпрос."),
]
WIKI_LLM_CONTEXT = (
    "Напиши въпроса и отговора изцяло на български език. "
    "Задай само един въпрос за един конкретен факт от текста: дата, година, число, име на човек или място. "
    "Избирай по-малко известен факт, чийто отговор е еднозначен. Не питай за мнения, причини или обобщения. "
    "Въпросът трябва да е разбираем сам по себе си: назови за кого или за какво се отнася. "
    "Не използвай изрази като „в текста“, „в контекста“ или „в документа“. "
    "Отговорът трябва да е едно кратко изречение само с този факт."
)
# dataset -> (personas, instructions); other datasets use the literature ones above
PROFILES = {"bg_wiki": (WIKI_PERSONAS, WIKI_LLM_CONTEXT)}


def load_documents(folder: Path) -> list[Document]:
    documents = []
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in SUPPORTED:
            continue
        text = "\n".join(block_text for _, block_text, _ in read_blocks(str(path)))
        documents.append(Document(doc_id=path.name, text=text, metadata={"file_name": path.name}))
    if not documents:
        raise SystemExit(f"No {', '.join(SUPPORTED)} files in {folder}")
    return documents


def passages(path: Path) -> list[str]:
    """
    Splits one document into passages along its headings, each at most CHUNKED_PASSAGE_CHARS long.
    The section's heading starts each passage, so a question can name what the passage is about.
    """
    blocks = read_blocks(str(path))
    title = next((t for _, t, style in blocks if style.lower().startswith("title")), path.stem)
    out, heading, current = [], "", []

    def flush():
        text = "\n".join(current).strip()
        if len(text) >= CHUNKED_MIN_PASSAGE_CHARS:
            out.append(f"{title} – {heading}\n{text}" if heading else f"{title}\n{text}")
        current.clear()

    for _, text, style in blocks:
        if style.lower().startswith(("heading", "title")):
            flush()
            heading = text if not style.lower().startswith("title") else ""
            continue
        if current and sum(len(t) for t in current) + len(text) > CHUNKED_PASSAGE_CHARS:
            flush()
        current.append(text)
    flush()
    return out


def pick_passages(all_passages: list[str], limit: int) -> list[str]:
    """At most `limit` random passages of one document, those with a number in them first (0 = all)."""
    if not limit or len(all_passages) <= limit:
        return all_passages
    shuffled = random.sample(all_passages, len(all_passages))
    return sorted(shuffled, key=lambda text: not any(c.isdigit() for c in text))[:limit]


def context_sources(graph) -> dict[str, str]:
    """
    Maps the text of every passage in the knowledge graph to the file it was split from, using the
    graph's own "child" links. Matching against the document text isn't enough: Ragas's splitter can
    join two separate parts of one document into one passage.
    """
    parent = {link.target.id: link.source for link in graph.relationships if link.type == "child"}
    sources = {}
    for node in graph.nodes:
        document = parent.get(node.id, node)
        file_name = document.properties["document_metadata"]["file_name"]
        text = node.properties["page_content"]
        if sources.setdefault(text, file_name) != file_name:
            raise ValueError(f"The same passage is in two files: {text[:80]!r}")
    return sources


def source_files(contexts: list[str], sources: dict[str, str]) -> list[str]:
    """The files that a sample's reference contexts come from."""
    files = []
    for context in contexts:
        # Multi-hop contexts start with a "<1-hop>" marker
        marked = context.startswith("<") and "-hop>" in context[:10]
        body = context.split(">\n\n", 1)[1] if marked else context
        if sources[body] not in files:
            files.append(sources[body])
    return files


def generate(folder: Path, size: int, reuse_graph: bool = False, only: str = "", tag: str = "",
             chunked: bool = False, per_document: int = 0):
    import httpx
    from ollama import AsyncClient
    from app.services.embeddings import build_embed_model
    from langchain_core.documents import Document as LangchainDocument
    from llama_index.llms.ollama import Ollama
    from ragas.dataset_schema import SingleTurnSample
    from ragas.run_config import RunConfig
    from ragas.testset import TestsetGenerator
    from ragas.testset.persona import Persona
    from ragas.testset.graph import KnowledgeGraph, Node, NodeType
    from ragas.testset.synthesizers import (
        MultiHopAbstractQuerySynthesizer,
        MultiHopSpecificQuerySynthesizer,
        SingleHopSpecificQuerySynthesizer,
    )
    from ragas.testset.synthesizers.base import QueryStyle
    from ragas.testset.transforms import apply_transforms, default_transforms
    from ragas.testset.transforms.extractors.llm_based import NERExtractor

    def adjusted(synthesizer_class):
        class Adjusted(synthesizer_class):
            # By default Ragas also writes misspelled and ungrammatical questions
            def prepare_combinations(self, *args, **kwargs):
                combinations = super().prepare_combinations(*args, **kwargs)
                for combination in combinations:
                    combination["styles"] = [QueryStyle.PERFECT_GRAMMAR]
                return combinations

            # In Ragas 0.4.4, raise_exceptions=False doesn't get a run past a failed sample: generate()
            # then crashes while collecting the results. An empty sample is left out and counted below.
            async def generate_sample(self, scenario, callbacks=None):
                try:
                    return await super().generate_sample(scenario, callbacks)
                except Exception as e:
                    print(f"Sample failed ({type(e).__name__}): {str(e)[:200]}", flush=True)
                    return SingleTurnSample()

        return Adjusted

    random.seed(SEED)
    personas, llm_context = PROFILES.get(folder.name, (PERSONAS, LLM_CONTEXT))
    wanted = only.split("|")  # "a|b": files whose name contains a or b
    documents = [d for d in load_documents(ROOT / "eval_documents" / folder.name)
                 if any(w in d.metadata["file_name"] for w in wanted)]
    if not documents:
        raise SystemExit(f"No file name in eval_documents/{folder.name} contains {only!r}")
    suffix = f"_{tag}" if tag else ""
    print(f"{len(documents)} LlamaIndex documents:")
    for d in documents:
        print(f"  {len(d.text):>6} chars  {d.metadata['file_name']}")

    # Ragas runs each stage in a new asyncio event loop. A connection kept open from the previous loop
    # fails there with "Event loop is closed", so the clients must not reuse connections.
    no_reuse = {"limits": httpx.Limits(max_keepalive_connections=0)}
    llm = Ollama(
        model=LLM_MODEL, base_url=OLLAMA_URL, request_timeout=600.0, thinking=False, json_mode=True,
        temperature=0.3, context_window=CHUNKED_CONTEXT_WINDOW if chunked else CONTEXT_WINDOW,
        # num_predict caps the length of a reply, so a model that starts repeating itself can't run on
        additional_kwargs={"seed": SEED, "num_predict": MAX_REPLY_TOKENS},
        async_client=AsyncClient(host=OLLAMA_URL, timeout=600.0, **no_reuse),
    )
    embeddings = build_embed_model()
    generator = TestsetGenerator.from_llama_index(llm, embeddings, llm_context=llm_context)

    # One request at a time: a single local Ollama can't serve Ragas's default of 16 in parallel
    run_config = RunConfig(max_workers=1, timeout=900, max_retries=3, seed=SEED)

    # The same steps as generator.generate_with_llamaindex_docs(), split in two because which question
    # types are possible is only known once the knowledge graph exists. Building the graph is the slow
    # part, so it is saved: --reuse-graph skips it (only while the documents are unchanged).
    graph_path = folder / f"knowledge_graph{suffix}.json"
    if reuse_graph:
        graph = KnowledgeGraph.load(graph_path)
    elif chunked:
        graph = KnowledgeGraph(nodes=[
            Node(type=NodeType.CHUNK, properties={"page_content": text, "document_metadata": d.metadata})
            for d in documents
            for text in pick_passages(
                passages(ROOT / "eval_documents" / folder.name / d.metadata["file_name"]), per_document)
        ])
        print(f"{len(graph.nodes)} passages")
        ner = NERExtractor(llm=generator.llm, filter_nodes=lambda node: node.type == NodeType.CHUNK)
        apply_transforms(graph, [ner], run_config)
        graph.save(graph_path)
    else:
        graph = KnowledgeGraph(nodes=[
            Node(type=NodeType.DOCUMENT, properties={"page_content": d.text, "document_metadata": d.metadata})
            for d in documents
        ])
        transforms = default_transforms(
            documents=[LangchainDocument(page_content=d.text) for d in documents],
            llm=generator.llm, embedding_model=generator.embedding_model,
        )
        apply_transforms(graph, transforms, run_config)
        graph.save(graph_path)
    generator.knowledge_graph = graph
    if chunked:
        generator.persona_list = [Persona(name=n, role_description=r) for n, r in personas]

    # Ragas's default mix: equal shares of the types the graph supports (multi-hop needs related passages)
    # --chunked: one passage per question only; there are no summaries for the multi-hop types
    classes = (SingleHopSpecificQuerySynthesizer,) if chunked else (
        SingleHopSpecificQuerySynthesizer, MultiHopAbstractQuerySynthesizer, MultiHopSpecificQuerySynthesizer)
    candidates = [adjusted(cls)(llm=generator.llm, llm_context=llm_context) for cls in classes]
    usable = []
    for synthesizer in candidates:
        try:
            if synthesizer.get_node_clusters(graph):
                usable.append(synthesizer)
        except ValueError as e:
            print(f"Skipping {synthesizer.name}: {e}")
    print(f"Question types used: {[u.name for u in usable]}")

    testset = generator.generate(
        testset_size=size,
        query_distribution=[(synthesizer, 1 / len(usable)) for synthesizer in usable],
        run_config=run_config,
        raise_exceptions=False,
    )

    samples = testset.to_list()
    # Saved before any processing, so an error below can't throw away the finished questions
    write_jsonl(folder / f"ragas_output{suffix}.jsonl", samples)

    sources = context_sources(graph)
    rows, failed = [], 0
    for sample in samples:
        question, answer = sample.get("user_input"), sample.get("reference")
        if not isinstance(question, str) or not isinstance(answer, str) or not question.strip() or not answer.strip():
            failed += 1
            continue
        contexts = sample.get("reference_contexts") or []
        files = source_files(contexts, sources)
        rows.append({
            "question_id": "-".join(filter(None, [folder.name, tag, f"{len(rows) + 1:03d}"])),
            "question": question.strip(),
            "answer": answer.strip(),
            "gold_file": files[0],
            "gold_files": files,
            "synthesizer": sample.get("synthesizer_name"),
            "reference_contexts": contexts,
        })
    return rows, failed


def apply_review(folder: Path):
    raw = []
    for path in sorted(folder.glob("testset_raw*.jsonl")):
        with open(path, encoding="utf-8") as f:
            raw += [json.loads(line) for line in f]
    if len({r["question_id"] for r in raw}) != len(raw):
        raise SystemExit("Two samples have the same question_id.")
    review = json.loads((folder / "review.json").read_text(encoding="utf-8"))
    dropped, corrected = review.get("dropped", {}), review.get("corrected", {})
    unknown = (set(dropped) | set(corrected)) - {r["question_id"] for r in raw}
    if unknown:
        raise SystemExit(f"review.json names questions that don't exist: {sorted(unknown)}")

    kept = []
    for row in raw:
        if row["question_id"] in dropped:
            continue
        changes = corrected.get(row["question_id"], {})
        row = {**row, **{k: v for k, v in changes.items() if k in ("question", "answer", "gold_files")}}
        row["gold_file"] = row["gold_files"][0]
        kept.append(row)
    write_jsonl(folder / "questions.jsonl", kept)
    print(f"questions.jsonl: {len(kept)} questions ({len(dropped)} dropped, {len(corrected)} corrected)")


def write_jsonl(path: Path, rows: list[dict]):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="bg", help="folder under evaluation/datasets/")
    parser.add_argument("--size", type=int, default=30, help="how many samples to ask Ragas for")
    parser.add_argument("--apply-review", action="store_true", help="write questions.jsonl from the review")
    parser.add_argument("--reuse-graph", action="store_true", help="use the saved knowledge_graph.json")
    parser.add_argument("--only", default="", help="use only the files whose name contains this text ('a|b': a or b)")
    parser.add_argument("--chunked", action="store_true",
                        help="split long documents into passages; single-hop questions, 8k context")
    parser.add_argument("--per-document", type=int, default=0,
                        help="with --chunked: use at most N passages of each document, so that long documents "
                             "don't get most of the questions")
    parser.add_argument("--tag", default="", help="suffix for the output files of an extra run")
    parser.add_argument("--force", action="store_true", help="overwrite an existing testset_raw.jsonl")
    args = parser.parse_args()
    folder = EVAL_DIR / "datasets" / args.dataset

    if args.apply_review:
        apply_review(folder)
        return
    if args.only and not args.tag:
        raise SystemExit("--only needs --tag, so it doesn't replace the output of the full run.")
    raw_path = folder / (f"testset_raw_{args.tag}.jsonl" if args.tag else "testset_raw.jsonl")
    if raw_path.exists() and not args.force:
        raise SystemExit(f"{raw_path} exists. A new run would give other questions; use --force to replace it.")
    rows, failed = generate(folder, args.size, args.reuse_graph, args.only, args.tag, args.chunked,
                            args.per_document)
    write_jsonl(raw_path, rows)
    print(f"Wrote {len(rows)} samples to {raw_path} ({failed} failed to generate). Review them next.")


if __name__ == "__main__":
    main()
