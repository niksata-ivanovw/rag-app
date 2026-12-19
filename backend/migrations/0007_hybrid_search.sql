-- 0007: keyword (full-text) search next to the vector search, and a per-user switch for hybrid search.
--
-- content_tsv is a generated column, so Postgres fills it for the existing chunks while it adds the column
-- (this rewrites document_chunks once) and keeps it up to date on every insert; ingestion needs no change.
-- The 'simple' configuration only lowercases and splits into words: Postgres has no Bulgarian stemmer,
-- and an English one would mangle Bulgarian words. Different word forms ("закон" / "закона") therefore don't
-- match each other here; the vector search, which runs alongside, covers those.

ALTER TABLE document_chunks
    ADD COLUMN content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED;

CREATE INDEX document_chunks_content_tsv_idx ON document_chunks USING gin (content_tsv);

-- run the vector search and the keyword search, fuse them, then rerank (only if the reranker is on)
ALTER TABLE user_settings
    ADD COLUMN hybrid_enabled BOOLEAN NOT NULL DEFAULT FALSE;
