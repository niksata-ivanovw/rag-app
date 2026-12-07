"""
embeddings.py - the embedding model shared by the API, the ingestion scripts and the evaluation.

The model runs inside the Python process (Hugging Face), not in Ollama. The first load downloads
about 2.2 GB. It reads at most 512 tokens of a text and ignores the rest.

Stored vectors are only comparable with query vectors from the same model. After changing the model,
run scripts/reingest.py.

Use get_query_embedding for questions and get_text_embedding(_batch) for document text: they add
different prefixes.
"""
import threading

from llama_index.embeddings.huggingface import HuggingFaceEmbedding

EMBED_MODEL = "intfloat/multilingual-e5-large"

# Queries run in worker threads and uploads on the event loop thread. Calling one model from two
# threads at once isn't safe (on a Mac GPU it can crash the process), so calls take turns.
_encode_lock = threading.Lock()


class E5Embedding(HuggingFaceEmbedding):
    def _embed(self, inputs, prompt_name=None):
        with _encode_lock:
            return super()._embed(inputs, prompt_name)


def build_embed_model() -> E5Embedding:
    # e5 was trained with these prefixes; without them retrieval gets worse
    return E5Embedding(model_name=EMBED_MODEL, query_instruction="query: ", text_instruction="passage: ")
