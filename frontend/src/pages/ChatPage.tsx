import React, { useRef, useEffect, useState } from 'react';
import { useRag } from '../context/useRag';
import { ChatMessageItem } from '../components/ChatMessageItem';
import { ChatInput } from '../components/ChatInput';
import { ScopeSelector } from '../components/ScopeSelector';
import { ConfirmModal } from '../components/ConfirmModal';
import { Trash2, Plus, FileSearch, RotateCcw, ArrowUpRight } from 'lucide-react';

const SAMPLE_PROMPTS = [
  'Какво символизират ръцете и косата при Фотев?',
  'Кога е написана елегията на Дебелянов?',
  'Какви са основните мотиви и теми в текста?',
];

export const ChatPage: React.FC = () => {
  const {
    messages,
    isQuerying,
    sendMessage,
    lastQuestion,
    regenerateLastAnswer,
    sessions,
    activeSessionId,
    startNewChat,
    deleteSession,
  } = useRag();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const activeSession = sessions.find((s) => s.id === activeSessionId);

  const handleDelete = async () => {
    if (activeSessionId === null) return;
    setIsDeleting(true);
    await deleteSession(activeSessionId);
    setIsDeleting(false);
    setConfirmDelete(false);
  };
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: isQuerying ? 'auto' : 'smooth', block: 'end' });
  }, [messages, isQuerying]);

  const lastIsAssistant = messages.length > 0 && messages[messages.length - 1].role === 'assistant';

  return (
    <section className="card chat-card">
      <div className="chat-head">
        <ScopeSelector />
        {messages.length > 0 && (
          <div className="chat-head-actions">
            <button type="button" className="btn btn-outline btn-sm" onClick={startNewChat}>
              <Plus size={15} />
              <span>Нов чат</span>
            </button>
            {activeSessionId !== null && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setConfirmDelete(true)}>
                <Trash2 size={15} />
                <span>Изтрий чата</span>
              </button>
            )}
          </div>
        )}
      </div>

      <div className="chat-scroll">
        {messages.length === 0 ? (
          <div className="chat-welcome">
            <div className="welcome-mark">
              <FileSearch size={28} />
            </div>
            <h2 className="welcome-title">Питайте за документите си</h2>
            <p className="welcome-desc">
              Асистентът търси в качените документи и показва откъсите, на които се опира.
            </p>
            <div className="prompt-grid">
              {SAMPLE_PROMPTS.map((prompt) => (
                <button key={prompt} type="button" className="prompt-card" onClick={() => sendMessage(prompt)}>
                  <span>{prompt}</span>
                  <ArrowUpRight size={16} />
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="chat-thread">
            {messages.map((message) => (
              <ChatMessageItem key={message.id} message={message} />
            ))}
            <div ref={endRef} />
          </div>
        )}
      </div>

      <div className="chat-foot">
        {lastIsAssistant && !isQuerying && lastQuestion !== null && (
          <button
            type="button"
            className="btn btn-outline btn-sm regenerate-btn"
            onClick={regenerateLastAnswer}
            title={`Нов отговор на: „${lastQuestion}“`}
          >
            <RotateCcw size={15} />
            <span>Генерирай отново</span>
          </button>
        )}
        <ChatInput />
      </div>

      <ConfirmModal
        isOpen={confirmDelete}
        title="Изтриване на чат"
        filename={activeSession?.title ?? ''}
        message="Сигурни ли сте, че искате да изтриете този чат? Всички съобщения в него ще бъдат изтрити."
        callout="Документите ви не се променят и останалите чатове остават."
        confirmLabel="Изтрий чата"
        isDeleting={isDeleting}
        onConfirm={handleDelete}
        onCancel={() => setConfirmDelete(false)}
      />
    </section>
  );
};
