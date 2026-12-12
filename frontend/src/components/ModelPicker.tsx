import React, { useEffect, useRef, useState } from 'react';
import { Check, Download, Loader2, X } from 'lucide-react';
import { api } from '../api/client';
import type { ModelItem, ModelsResponse } from '../types';

interface ModelPickerProps {
  models: ModelsResponse | null;
  /** The model chosen in the form (installed or not saved yet) */
  selected: string;
  onSelect: (name: string) => void;
  /** Called after an installation, to reload the list */
  onInstalled: (name: string) => Promise<void>;
}

const formatSize = (bytes: number | null): string =>
  bytes ? `${(bytes / 1024 ** 3).toFixed(1)} GB` : '';

/**
 * The models Ollama has, plus suggestions that are not installed. A model is never downloaded on its own:
 * only the "Инсталирай" button starts a download, and only an installed model can be selected.
 */
export const ModelPicker: React.FC<ModelPickerProps> = ({ models, selected, onSelect, onInstalled }) => {
  const [installing, setInstalling] = useState<string | null>(null);
  const [progress, setProgress] = useState<{ label: string; percent: number | null }>({ label: '', percent: null });
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [customName, setCustomName] = useState('');
  const abortRef = useRef<AbortController | null>(null);

  // Leaving the page cancels a running download (Ollama keeps what it has and continues next time)
  useEffect(() => () => abortRef.current?.abort(), []);

  const install = async (name: string) => {
    const wanted = name.trim();
    if (!wanted || installing) return;
    setInstalling(wanted);
    setError(null);
    setNotice(null);
    setProgress({ label: 'Започва изтеглянето…', percent: null });
    const controller = new AbortController();
    abortRef.current = controller;
    let failed: string | null = null;
    try {
      await api.pullModel(
        wanted,
        (event) => {
          if (event.error) {
            failed = event.error;
            return;
          }
          const percent = event.total ? Math.round(((event.completed ?? 0) / event.total) * 100) : null;
          setProgress((prev) => ({ label: event.status ?? prev.label, percent }));
        },
        controller.signal
      );
      if (failed) {
        setError(`Моделът „${wanted}“ не можа да се инсталира: ${failed}`);
      } else {
        await onInstalled(wanted);
        setCustomName('');
      }
    } catch (err) {
      if (controller.signal.aborted) {
        setNotice(`Инсталирането на „${wanted}“ е прекъснато. Каквото е изтеглено, остава и се продължава при следващ опит.`);
      } else {
        console.error('Model install failed:', err);
        setError(`Моделът „${wanted}“ не можа да се инсталира. Проверете дали Ollama работи.`);
      }
    } finally {
      abortRef.current = null;
      setInstalling(null);
    }
  };

  if (!models) return <p className="setting-desc">Зареждане на моделите…</p>;

  // A chosen model that was removed from Ollama meanwhile still shows up, as not installed
  const list: ModelItem[] = models.models.some((m) => m.name === selected)
    ? models.models
    : [...models.models, { name: selected, installed: false, size_bytes: null }];

  const row = (m: ModelItem) => {
    const isInstalling = installing === m.name;
    return (
      <li key={m.name} className={`model-row ${selected === m.name ? 'selected' : ''}`}>
        <div className="model-info">
          <span className="model-name">{m.name}</span>
          <span className="model-meta">
            {m.name === models.default_model && 'по подразбиране · '}
            {m.installed ? `инсталиран${m.size_bytes ? ` · ${formatSize(m.size_bytes)}` : ''}` : 'не е инсталиран'}
          </span>
        </div>
        {m.installed ? (
          <button
            type="button"
            className={`btn btn-sm ${selected === m.name ? 'btn-primary' : 'btn-outline'}`}
            onClick={() => onSelect(m.name)}
            disabled={Boolean(installing)}
          >
            {selected === m.name && <Check size={15} />}
            <span>{selected === m.name ? 'Избран' : 'Избери'}</span>
          </button>
        ) : (
          <button type="button" className="btn btn-outline btn-sm" onClick={() => install(m.name)} disabled={Boolean(installing)}>
            {isInstalling ? <Loader2 size={15} className="spin" /> : <Download size={15} />}
            <span>{isInstalling ? 'Инсталира се…' : 'Инсталирай'}</span>
          </button>
        )}
      </li>
    );
  };

  return (
    <div className="model-picker">
      {!models.ollama_online && (
        <div className="upload-status-banner warning" role="alert">
          <span className="status-content">
            Ollama не отговаря. Стартирайте го, за да виждате и инсталирате модели.
          </span>
        </div>
      )}

      <ul className="model-list">{list.map(row)}</ul>

      {installing && (
        <div className="model-progress" role="status">
          <div className="progress-track">
            <div
              className={`progress-bar ${progress.percent === null ? 'indeterminate' : ''}`}
              style={progress.percent === null ? undefined : { width: `${progress.percent}%` }}
            />
          </div>
          <div className="model-progress-foot">
            <span className="setting-desc">
              {installing}: {progress.label}
              {progress.percent !== null && ` · ${progress.percent}%`}. Не напускайте страницата, докато тече.
            </span>
            <button type="button" className="btn btn-outline btn-sm" onClick={() => abortRef.current?.abort()}>
              <X size={15} />
              <span>Прекрати</span>
            </button>
          </div>
        </div>
      )}
      {notice && !installing && <p className="setting-desc">{notice}</p>}
      {error && (
        <div className="upload-status-banner error" role="alert">
          <span className="status-content">{error}</span>
        </div>
      )}

      <p className="setting-desc">
        Моделите не се теглят сами. Всеки е няколко гигабайта и изтеглянето може да отнеме минути, затова един модел
        може да бъде избран едва след като го инсталирате.
      </p>
      <form
        className="model-custom"
        onSubmit={(e) => {
          e.preventDefault();
          install(customName);
        }}
      >
        <input
          className="form-input"
          value={customName}
          onChange={(e) => setCustomName(e.target.value)}
          placeholder="Друг модел от Ollama, напр. llama3.1:8b"
          aria-label="Име на модел от Ollama"
          disabled={Boolean(installing)}
        />
        <button type="submit" className="btn btn-outline" disabled={!customName.trim() || Boolean(installing)}>
          <Download size={16} />
          <span>Инсталирай</span>
        </button>
      </form>
    </div>
  );
};
