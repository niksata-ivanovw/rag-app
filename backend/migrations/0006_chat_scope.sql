-- 0006: every chat keeps its own document scope.
--
-- Before, the documents a question searched in were chosen in the browser and shared by all chats. Now a chat
-- stores them: NULL = all of the user's documents. Like chat_messages.scope this is not a foreign key, so
-- deleting a document doesn't have to touch the chats; ids of deleted documents are ignored when searching.

ALTER TABLE chat_sessions ADD COLUMN document_ids BIGINT[];
