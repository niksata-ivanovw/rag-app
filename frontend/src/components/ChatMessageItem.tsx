import React from 'react';
import { User, AlertTriangle, FileText, CircleStop } from 'lucide-react';
import { LogoMark } from './Logo';
import type { ChatMessage } from '../types';
import { SourceCollapsible } from './SourceCollapsible';
import ReactMarkDown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { useT } from '../i18n';

interface ChatMessageItemProps {
  message: ChatMessage;
}

/** Memoized: while an answer streams, only the message that changes re-renders (and re-parses its markdown). */
export const ChatMessageItem = React.memo(function ChatMessageItem({ message }: ChatMessageItemProps) {
  const t = useT();
  const isUser = message.role === 'user';
  const waitingForFirstToken = message.streaming && !message.content;
  const scope = message.targetFiles ?? [];

  return (
    <div className={`msg ${isUser ? 'msg-user' : 'msg-ai'} ${message.error ? 'msg-error' : ''}`}>
      <div className={`msg-avatar ${isUser ? 'avatar-user' : 'avatar-ai'} ${message.streaming ? 'pulse' : ''}`}>
        {isUser ? <User size={17} /> : message.error ? <AlertTriangle size={17} /> : <LogoMark className="avatar-logo" title="" />}
      </div>

      <div className="msg-body">
        <div className="msg-meta">
          <span className="msg-author">{isUser ? t.message.you : t.message.assistant}</span>
          <span className="msg-time">{waitingForFirstToken ? t.message.answering : message.timestamp}</span>
          {isUser && scope.length > 0 && (
            <span className="msg-scope" title={t.message.searchedIn(scope.join(', '))}>
              <FileText size={11} />
              {scope.length === 1 ? scope[0] : t.message.documents(scope.length)}
            </span>
          )}
          {message.stopped && (
            <span className="msg-stopped" title={t.message.stoppedTitle}>
              <CircleStop size={11} />
              {t.message.stopped}
            </span>
          )}
        </div>

        {waitingForFirstToken ? (
          <div className="msg-bubble typing">
            <span className="typing-dot" />
            <span className="typing-dot" />
            <span className="typing-dot" />
          </div>
        ) : (
          <div className="msg-bubble markdown">
            {message.stopped && !message.content ? (
              <p className="msg-stopped-empty">{t.message.stoppedEmpty}</p>
            ) : (
              <ReactMarkDown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkDown>
            )}
            {message.streaming && <span className="stream-caret" aria-hidden="true" />}
          </div>
        )}

        {!isUser && message.sources && message.sources.length > 0 && (
          <SourceCollapsible sources={message.sources} />
        )}
      </div>
    </div>
  );
});
