-- 0005: per-user settings (Settings page).
--
-- One row per user, created the first time the user saves a setting; a user without a row gets the defaults
-- below from the application. answer_model NULL = the application's default model.

CREATE TABLE user_settings (
    user_id             BIGINT PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    -- chunks that reach the LLM per question
    top_k               INTEGER NOT NULL DEFAULT 4 CHECK (top_k BETWEEN 1 AND 10),
    -- rerank the retrieved chunks with the cross-encoder (only has an effect if the server loaded it)
    rerank_enabled      BOOLEAN NOT NULL DEFAULT TRUE,
    -- the user's own system prompt; '' = the application's default prompt
    system_prompt       TEXT NOT NULL DEFAULT '' CHECK (char_length(system_prompt) <= 4000),
    -- Ollama model that writes the answers; must be installed
    answer_model        TEXT CHECK (answer_model IS NULL OR char_length(answer_model) <= 100),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
