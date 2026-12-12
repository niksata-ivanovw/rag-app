import React from 'react';
import { FileText, Trash2, Calendar, HardDrive, Layers, Check } from 'lucide-react';
import type { DocumentItem } from '../types';
import { useRag } from '../context/useRag';
import { useT } from '../i18n';
import type { Dictionary } from '../i18n/bg';

interface DocumentCardProps {
  document: DocumentItem;
  onDeleteRequest: (document: DocumentItem) => void;
}

const formatFileSize = (bytes: number): string => {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
};

const formatDate = (dateStr: string | null, t: Dictionary): string => {
  if (!dateStr) return t.documentCard.unknownDate;
  const d = new Date(dateStr);
  if (Number.isNaN(d.getTime())) return dateStr;
  return d.toLocaleDateString(t.locale, { year: 'numeric', month: 'short', day: 'numeric' });
};

const STATUS: Record<string, { key: 'indexed' | 'minioOnly'; tone: string }> = {
  indexed: { key: 'indexed', tone: 'ok' },
  uploaded_only: { key: 'minioOnly', tone: 'warn' },
};

export const DocumentCard: React.FC<DocumentCardProps> = ({ document, onDeleteRequest }) => {
  const t = useT();
  const { selectedDocumentIds, toggleSelectDocument } = useRag();
  const isSelected = selectedDocumentIds.includes(document.id);
  const isPdf = document.filename.toLowerCase().endsWith('.pdf');
  const status = STATUS[document.status] ?? { key: 'noFile' as const, tone: 'bad' };

  return (
    <article className={`doc-card ${isSelected ? 'selected' : ''}`}>
      <div className="doc-top">
        <div className={`doc-icon ${isPdf ? 'pdf' : 'docx'}`}>
          <FileText size={20} />
        </div>
        <button
          type="button"
          className="icon-btn icon-btn-danger"
          title={t.documentCard.delete(document.filename)}
          aria-label={t.documentCard.delete(document.filename)}
          onClick={() => onDeleteRequest(document)}
        >
          <Trash2 size={16} />
        </button>
      </div>

      <h3 className="doc-name" title={document.filename}>{document.filename}</h3>

      <div className="doc-meta">
        <span><Calendar size={13} />{formatDate(document.upload_date, t)}</span>
        <span><HardDrive size={13} />{formatFileSize(document.size)}</span>
        <span><Layers size={13} />{t.documentCard.chunks(document.chunks_count)}</span>
      </div>

      <div className="doc-bottom">
        <span className={`tag tag-${status.tone}`}>
          <span className="tag-dot" />
          {t.documentCard[status.key]}
        </span>
        <button
          type="button"
          className={`select-chip ${isSelected ? 'active' : ''}`}
          onClick={() => toggleSelectDocument(document)}
          aria-pressed={isSelected}
          title={isSelected ? t.documentCard.removeFromSearch : t.documentCard.addToSearch}
        >
          {isSelected && <Check size={14} />}
          {isSelected ? t.documentCard.selected : t.documentCard.use}
        </button>
      </div>
    </article>
  );
};
