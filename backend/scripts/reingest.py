"""
scripts/reingest.py - rebuilds the chunks and vectors of stored documents from their original files in MinIO.

Run it after changing the embedding model or the chunker: vectors from different models can't be
compared, and the chunker uses the model to decide where to split.

Only document_chunks changes; documents, files and chat history are left as they are. Each document is
replaced in its own transaction. One that fails keeps its old chunks, and the script exits with an error:
run it again before using the app, or searches will mix vectors from two models.

Stop the API first.

Usage (from backend/):
    python scripts/reingest.py --dry-run                 # read, chunk and embed; write nothing
    python scripts/reingest.py                           # every document of every account
    python scripts/reingest.py --email owner@example.com # one account
"""
import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.dependencies import DatabasePool
from app.services.embeddings import EMBED_MODEL, build_embed_model
from app.services.ingestion_service import IngestionService
from app.services.storage_service import MinioStorageService


def list_documents(db_pool: DatabasePool, email: str | None) -> list[tuple]:
    """(document id, file name, storage key, current number of chunks)"""
    conn = db_pool.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.id, d.filename, d.storage_key,
                       (SELECT COUNT(*) FROM document_chunks c WHERE c.document_id = d.id)
                FROM documents d
                JOIN users u ON u.id = d.user_id
                WHERE %(email)s::text IS NULL OR u.email = %(email)s
                ORDER BY d.id
                """,
                {"email": email.strip().lower() if email else None},
            )
            return cur.fetchall()
    finally:
        db_pool.release_connection(conn)


def main() -> int:
    parser = argparse.ArgumentParser(description="Rebuild chunks and vectors from the stored files.")
    parser.add_argument("--email", help="only this account's documents")
    parser.add_argument("--dry-run", action="store_true", help="do all the work but write nothing")
    args = parser.parse_args()

    db_pool = DatabasePool()
    try:
        documents = list_documents(db_pool, args.email)
        if not documents:
            print("No documents found.")
            return 1 if args.email else 0

        print(f"{len(documents)} document(s), model {EMBED_MODEL}{' (dry run)' if args.dry_run else ''}")
        service = IngestionService(db_pool, build_embed_model())
        storage = MinioStorageService()

        failed, old_total, new_total = [], 0, 0
        for number, (document_id, filename, storage_key, old_count) in enumerate(documents, start=1):
            print(f"[{number}/{len(documents)}] {filename}:", end=" ", flush=True)
            try:
                new_count = service.reindex(
                    document_id,
                    filename,
                    storage.download_file(storage_key),
                    old_count=old_count,
                    dry_run=args.dry_run,
                )
            except Exception as e:
                print(f"FAILED ({type(e).__name__}: {e})")
                failed.append(filename)
                continue
            print(f"{old_count} -> {new_count} chunks")
            old_total += old_count
            new_total += new_count

        print(f"Done: {len(documents) - len(failed)} document(s), {old_total} -> {new_total} chunks.")
        if failed:
            print(f"{len(failed)} FAILED and kept their old chunks: {', '.join(failed)}")
            return 1
        return 0
    finally:
        db_pool.close_all()


if __name__ == "__main__":
    sys.exit(main())
