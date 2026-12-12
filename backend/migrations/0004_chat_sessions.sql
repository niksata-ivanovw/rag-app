-- 0004: several chats per user account.
--
-- Before: chat_messages had only user_id, so an account had exactly one conversation.
-- Now a user has many chat_sessions and every message belongs to one of them. Documents,
-- chunks and the vector index are untouched: they stay per account and are shared by all
-- of the account's chats.

CREATE TABLE chat_sessions (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title      TEXT NOT NULL DEFAULT 'Нов чат',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- bumped on every new question; the chat list is sorted by it
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- "all chats of user X, most recent first"
CREATE INDEX chat_sessions_user_id_idx ON chat_sessions (user_id, updated_at DESC);

ALTER TABLE chat_messages
    ADD COLUMN session_id BIGINT REFERENCES chat_sessions (id) ON DELETE CASCADE;

-- Each user's existing conversation becomes their first chat, keeping its dates
INSERT INTO chat_sessions (user_id, created_at, updated_at)
SELECT user_id, MIN(created_at), MAX(created_at)
FROM chat_messages
GROUP BY user_id;

UPDATE chat_messages m
SET session_id = s.id
FROM chat_sessions s
WHERE s.user_id = m.user_id;

ALTER TABLE chat_messages ALTER COLUMN session_id SET NOT NULL;

-- history of one chat, in order
CREATE INDEX chat_messages_session_id_idx ON chat_messages (session_id, id);

-- Replaced by the (session_id, id) index above
DROP INDEX chat_messages_user_id_idx;

-- user_id stays on chat_messages, and the "one generating answer per user" index from 0003 stays too:
-- answers run on a single local Ollama, so two chats of the same account can't generate at once
-- (a second question gets 409, as a second tab does today).
