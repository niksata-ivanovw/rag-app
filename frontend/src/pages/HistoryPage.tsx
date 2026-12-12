import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Check, MessageSquarePlus, Pencil, Trash2, X } from 'lucide-react';
import { useRag } from '../context/useRag';
import { ConfirmModal } from '../components/ConfirmModal';
import type { ChatSession } from '../types';

const formatDate = (iso: string): string => new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });

/** Every question has an answer, so a chat holds about half as many questions as messages */
const questionsLabel = (messageCount: number): string => {
  const questions = Math.ceil(messageCount / 2);
  if (questions === 0) return 'Празен чат';
  return questions === 1 ? '1 въпрос' : `${questions} въпроса`;
};

export const HistoryPage: React.FC = () => {
  const { sessions, renameSession, deleteSession, startNewChat } = useRag();
  const navigate = useNavigate();

  const [editingId, setEditingId] = useState<number | null>(null);
  const [draftTitle, setDraftTitle] = useState('');
  const [toDelete, setToDelete] = useState<ChatSession | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const startEditing = (session: ChatSession) => {
    setEditingId(session.id);
    setDraftTitle(session.title);
  };

  const saveTitle = async (session: ChatSession) => {
    const title = draftTitle.trim();
    setEditingId(null);
    if (title && title !== session.title) await renameSession(session.id, title);
  };

  const confirmDelete = async () => {
    if (!toDelete) return;
    setIsDeleting(true);
    await deleteSession(toDelete.id);
    setIsDeleting(false);
    setToDelete(null);
  };

  return (
    <section className="card">
      <div className="card-head card-head-center">
        <div>
          <h2 className="card-title">История на чатовете</h2>
        </div>
        <div className="card-actions">
          <button type="button" className="btn btn-primary btn-sm" onClick={startNewChat}>
            <MessageSquarePlus size={16} />
            <span>Нов чат</span>
          </button>
        </div>
      </div>

      {sessions.length === 0 ? (
        <p className="card-desc">Още нямате чатове. Започнете нов чат и той ще се появи тук.</p>
      ) : (
        <div className="chat-history-list">
          {sessions.map((session) => (
            <div key={session.id} className="chat-row">
              {editingId === session.id ? (
                <>
                  <input
                    className="chat-row-input"
                    value={draftTitle}
                    maxLength={60}
                    autoFocus
                    onChange={(e) => setDraftTitle(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') saveTitle(session);
                      if (e.key === 'Escape') setEditingId(null);
                    }}
                    aria-label="Име на чата"
                  />
                  <div className="chat-row-actions">
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => saveTitle(session)} aria-label="Запази">
                      <Check size={16} />
                    </button>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditingId(null)} aria-label="Отказ">
                      <X size={16} />
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <button type="button" className="chat-row-main" onClick={() => navigate(`/chat/${session.id}`)}>
                    <span className="chat-row-title">{session.title}</span>
                    <span className="chat-row-meta">
                      {questionsLabel(session.message_count)} · {formatDate(session.updated_at)}
                    </span>
                  </button>
                  <div className="chat-row-actions">
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => startEditing(session)} aria-label="Преименувай">
                      <Pencil size={16} />
                    </button>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => setToDelete(session)} aria-label="Изтрий">
                      <Trash2 size={16} />
                    </button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      )}

      <ConfirmModal
        isOpen={Boolean(toDelete)}
        title="Изтриване на чат"
        filename={toDelete?.title ?? ''}
        message="Сигурни ли сте, че искате да изтриете този чат? Всички съобщения в него ще бъдат изтрити."
        callout="Документите ви не се променят и останалите чатове остават."
        confirmLabel="Изтрий чата"
        isDeleting={isDeleting}
        onConfirm={confirmDelete}
        onCancel={() => setToDelete(null)}
      />
    </section>
  );
};
