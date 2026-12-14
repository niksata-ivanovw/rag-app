import React, { useRef, useState } from 'react';
import { Upload, FileUp, CheckCircle2, AlertCircle, AlertTriangle, X, Loader2, Clock } from 'lucide-react';
import { useRag } from '../context/useRag';
import { tr, useT } from '../i18n';

type ItemState = 'queued' | 'sending' | 'indexing' | 'done' | 'duplicate' | 'error' | 'rejected';

interface QueueItem {
  key: string;
  file: File;
  state: ItemState;
  /** Share of the file sent so far (0-1), while state is 'sending' */
  progress: number;
  /** Chunks created, once done */
  chunks?: number;
  /** Error text for duplicate / error / rejected */
  message?: string;
}

const VALID_EXTENSIONS = ['.pdf', '.docx'];
const ACTIVE: ItemState[] = ['queued', 'sending', 'indexing'];
const FAILED: ItemState[] = ['duplicate', 'error', 'rejected'];

const hasValidExtension = (file: File) => VALID_EXTENSIONS.some((ext) => file.name.toLowerCase().endsWith(ext));

const formatSize = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

let keyCounter = 0;

/**
 * Upload of one or more PDF/DOCX files. Files are sent one at a time (the server embeds with a single local model,
 * so parallel uploads would only compete for it); every file gets its own row with its status, and a file that
 * fails does not stop the others. Files added while a batch runs join the end of the queue.
 */
export const UploadSection: React.FC = () => {
  const t = useT();
  const { uploadDocument } = useRag();
  const [isDragging, setIsDragging] = useState(false);
  const [items, setItems] = useState<QueueItem[]>([]);

  const fileInputRef = useRef<HTMLInputElement>(null);
  /** Files waiting to be sent, in order; the worker loop takes them from the front */
  const pendingRef = useRef<QueueItem[]>([]);
  const runningRef = useRef(false);
  /** Names that are waiting or being processed, so the same file is not queued twice */
  const activeNamesRef = useRef<Set<string>>(new Set());

  const updateItem = (key: string, patch: Partial<QueueItem>) =>
    setItems((prev) => prev.map((it) => (it.key === key ? { ...it, ...patch } : it)));

  const runQueue = async () => {
    if (runningRef.current) return;
    runningRef.current = true;
    try {
      let next: QueueItem | undefined;
      while ((next = pendingRef.current.shift())) {
        const item = next;
        updateItem(item.key, { state: 'sending', progress: 0 });
        const result = await uploadDocument(item.file, (fraction) => {
          // Once every byte is sent the server parses and embeds the file
          updateItem(item.key, fraction >= 1 ? { state: 'indexing', progress: 1 } : { progress: fraction });
        });
        activeNamesRef.current.delete(item.file.name);
        updateItem(
          item.key,
          result.success
            ? { state: 'done', chunks: result.chunks }
            : { state: result.duplicate ? 'duplicate' : 'error', message: result.message }
        );
      }
    } finally {
      runningRef.current = false;
    }
  };

  const addFiles = (files: File[]) => {
    if (files.length === 0) return;
    const added: QueueItem[] = files.map((file) => {
      const base = { key: `upload-${++keyCounter}`, file, progress: 0 };
      if (!hasValidExtension(file)) {
        return { ...base, state: 'rejected', message: tr().upload.badFormat(file.name) };
      }
      if (activeNamesRef.current.has(file.name)) {
        return { ...base, state: 'duplicate', message: tr().upload.alreadyQueued(file.name) };
      }
      activeNamesRef.current.add(file.name);
      return { ...base, state: 'queued' };
    });
    pendingRef.current.push(...added.filter((it) => it.state === 'queued'));
    setItems((prev) => [...prev, ...added]);
    void runQueue();
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    addFiles(Array.from(e.dataTransfer.files ?? []));
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    addFiles(Array.from(e.target.files ?? []));
    // Reset the input so picking the same files again still fires onChange
    e.target.value = '';
  };

  const removeItem = (key: string) => setItems((prev) => prev.filter((it) => it.key !== key));
  const clearFinished = () => setItems((prev) => prev.filter((it) => ACTIVE.includes(it.state)));

  const isBusy = items.some((it) => ACTIVE.includes(it.state));
  // Counts for the current list; files rejected before sending are not part of the batch progress
  const sent = items.filter((it) => it.state !== 'rejected');
  const finished = sent.filter((it) => !ACTIVE.includes(it.state)).length;
  const okCount = items.filter((it) => it.state === 'done').length;
  const failedCount = items.filter((it) => FAILED.includes(it.state)).length;

  const statusText = (it: QueueItem): string => {
    switch (it.state) {
      case 'queued':
        return t.upload.queued;
      case 'sending':
        return t.upload.sending(Math.round(it.progress * 100));
      case 'indexing':
        return t.upload.indexingShort;
      case 'done':
        return t.upload.indexed(it.chunks ?? 0);
      default:
        return it.message ?? t.upload.error;
    }
  };

  const statusIcon = (state: ItemState) => {
    switch (state) {
      case 'queued':
        return <Clock size={16} className="status-icon" />;
      case 'sending':
      case 'indexing':
        return <Loader2 size={16} className="status-icon spinner-icon" />;
      case 'done':
        return <CheckCircle2 size={16} className="status-icon" />;
      case 'duplicate':
        return <AlertTriangle size={16} className="status-icon" />;
      default:
        return <AlertCircle size={16} className="status-icon" />;
    }
  };

  return (
    <div className="upload-container">
      <div
        className={`upload-dropzone ${isDragging ? 'dragging' : ''} ${isBusy ? 'uploading' : ''}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          className="file-input-hidden"
          onChange={handleFileChange}
        />

        <div className="upload-icon-wrapper">
          {isBusy ? <Loader2 className="spinner-icon upload-icon" size={36} /> : <Upload className="upload-icon" size={36} />}
        </div>

        <div className="upload-texts">
          <h4 className="upload-title">
            {isBusy ? t.upload.batchProgress(Math.min(finished + 1, sent.length), sent.length) : t.upload.title}
          </h4>
          <p className="upload-subtitle">{isBusy ? `${t.upload.processingNote} ${t.upload.queuedHint}` : t.upload.dropHint}</p>
        </div>

        <button
          type="button"
          className="btn btn-primary upload-btn"
          onClick={(e) => {
            e.stopPropagation();
            fileInputRef.current?.click();
          }}
        >
          <FileUp size={16} />
          <span>{isBusy ? t.upload.addMore : t.upload.choose}</span>
        </button>
      </div>

      {items.length > 0 && (
        <div className="upload-queue">
          {!isBusy && (
            <div className="upload-queue-summary">
              <span>{t.upload.summary(okCount, failedCount)}</span>
              <button type="button" className="btn btn-ghost btn-sm" onClick={clearFinished}>
                {t.upload.clearList}
              </button>
            </div>
          )}
          <ul className="upload-queue-list" aria-label={t.upload.listLabel} aria-live="polite">
            {items.map((it) => (
              <li key={it.key} className={`upload-queue-item ${it.state}`}>
                {statusIcon(it.state)}
                <div className="upload-queue-body">
                  <div className="upload-queue-row">
                    <span className="upload-queue-name" title={it.file.name}>
                      {it.file.name}
                    </span>
                    <span className="upload-queue-size">{formatSize(it.file.size)}</span>
                  </div>
                  <div className="upload-queue-status">{statusText(it)}</div>
                  {it.state === 'sending' && (
                    <div className="upload-queue-bar" aria-hidden="true">
                      <div style={{ width: `${Math.round(it.progress * 100)}%` }} />
                    </div>
                  )}
                </div>
                {!ACTIVE.includes(it.state) && (
                  <button
                    type="button"
                    className="status-close-btn"
                    onClick={() => removeItem(it.key)}
                    aria-label={t.upload.removeItem}
                  >
                    <X size={15} />
                  </button>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
