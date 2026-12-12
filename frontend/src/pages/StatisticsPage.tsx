import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  FileText, Layers, MessagesSquare, MessageCircleQuestion, Timer,
  Target, ShieldCheck, Search, Crosshair, RefreshCw, ExternalLink, FlaskConical, AlertTriangle,
  type LucideIcon,
} from 'lucide-react';
import api from '../api/client';
import type { EvalRun, StatisticsResponse } from '../types';

/** MLflow metrics shown as tiles, in this order; scores are 0..1 and shown as % */
const SCORE_TILES: { key: string; label: string; icon: LucideIcon }[] = [
  { key: 'correctness', label: 'Коректност', icon: Target },
  { key: 'faithfulness', label: 'Вярност към източниците', icon: ShieldCheck },
  { key: 'retrieval_hit_at_k', label: 'Намерен верен документ (hit@k)', icon: Search },
  { key: 'context_precision', label: 'Прецизност на контекста', icon: Crosshair },
];

/** Columns of the runs table; old runs logged "answer_relevance", newer "answer_relevancy" */
const RUN_COLUMNS: { label: string; keys: string[] }[] = [
  { label: 'Коректност', keys: ['correctness'] },
  { label: 'Вярност', keys: ['faithfulness'] },
  { label: 'Релевантност', keys: ['answer_relevancy', 'answer_relevance'] },
  { label: 'Контекст', keys: ['context_precision'] },
  { label: 'hit@k', keys: ['retrieval_hit_at_k'] },
];

const DATASET_LABELS: Record<string, string> = { bg: 'Български', mini_wikipedia: 'English (mini Wikipedia)' };

const metric = (run: EvalRun | undefined, keys: string[]): number | undefined => {
  for (const k of keys) if (run?.metrics[k] !== undefined) return run.metrics[k];
  return undefined;
};
const pct = (v: number | undefined) => (v === undefined ? '—' : `${Math.round(v * 100)}%`);
const formatBytes = (b: number) =>
  b < 1024 * 1024 ? `${(b / 1024).toFixed(0)} KB` : `${(b / 1024 / 1024).toFixed(1)} MB`;
const formatDuration = (s: number | null) => {
  if (s === null) return '—';
  const m = Math.round(s / 60);
  return m < 60 ? `${m} мин` : `${Math.floor(m / 60)} ч ${m % 60} мин`;
};
const formatDate = (iso: string) => new Date(iso).toLocaleString('bg-BG', { dateStyle: 'medium', timeStyle: 'short' });
const formatDay = (day: string) => new Date(`${day}T00:00:00`).toLocaleDateString('bg-BG', { day: 'numeric', month: 'short' });

interface Tile { icon: LucideIcon; label: string; value: React.ReactNode; hint?: React.ReactNode }

const StatTiles: React.FC<{ tiles: Tile[] }> = ({ tiles }) => (
  <div className="stat-row">
    {tiles.map(({ icon: Icon, label, value, hint }) => (
      <div key={label} className="card stat-tile">
        <span className="stat-icon"><Icon size={20} /></span>
        <div>
          <div className="stat-value">{value}</div>
          <div className="stat-label">{label}</div>
          {hint && <div className="stat-hint">{hint}</div>}
        </div>
      </div>
    ))}
  </div>
);

/** "+5 pp" against the previous complete run of the same dataset */
const Delta: React.FC<{ now?: number; before?: number }> = ({ now, before }) => {
  if (now === undefined || before === undefined) return null;
  const d = Math.round((now - before) * 100);
  if (d === 0) return <span className="delta">без промяна спрямо предишния run</span>;
  return (
    <span className={`delta ${d > 0 ? 'delta-up' : 'delta-down'}`}>
      {d > 0 ? '▲' : '▼'} {Math.abs(d)} п.п. спрямо предишния run
    </span>
  );
};

export const StatisticsPage: React.FC = () => {
  const [data, setData] = useState<StatisticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dataset, setDataset] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.getStatistics());
    } catch {
      setError('Статистиката не можа да се зареди. Работи ли бекендът?');
    } finally {
      setLoading(false);
    }
  }, []);

  // First load: state is set only in the promise callbacks (loading starts as true)
  useEffect(() => {
    let active = true;
    api
      .getStatistics()
      .then((s) => active && setData(s))
      .catch(() => active && setError('Статистиката не можа да се зареди. Работи ли бекендът?'))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  const runs = useMemo(() => data?.evaluation.runs ?? [], [data]);
  const datasets = useMemo(
    // Bulgarian first: it is the app's main language
    () => Array.from(new Set(runs.map((r) => r.params.dataset).filter(Boolean))).sort((a, b) => (a === 'bg' ? -1 : b === 'bg' ? 1 : a.localeCompare(b))),
    [runs]
  );
  const activeDataset = dataset ?? datasets[0] ?? null;
  // newest first; incomplete runs have missing answers or scores, so their means are not compared
  const datasetRuns = runs.filter((r) => r.params.dataset === activeDataset || !r.params.dataset);
  const completeRuns = datasetRuns.filter((r) => r.complete && r.params.dataset === activeDataset);
  const [latest, previous] = completeRuns;

  if (!data) {
    return (
      <div className="docs-page">
        <section className="card">
          <div className="empty">
            {error ? <AlertTriangle size={28} /> : <RefreshCw size={28} className="spin" />}
            <p>{error ?? 'Зареждане на статистиката…'}</p>
            {error && <button type="button" className="btn btn-outline" onClick={load}>Опитай пак</button>}
          </div>
        </section>
      </div>
    );
  }

  const { usage, evaluation } = data;
  const answered = usage.answers_by_status.complete ?? 0;
  const failed = usage.answers_by_status.error ?? 0;
  const stopped = usage.answers_by_status.stopped ?? 0;
  const maxPerDay = Math.max(1, ...usage.questions_per_day.map((d) => d.count));
  const weekTotal = usage.questions_per_day.reduce((a, d) => a + d.count, 0);

  const usageTiles: Tile[] = [
    {
      icon: FileText,
      label: 'Документи',
      value: usage.documents,
      hint: `${usage.indexed_documents} индексирани · ${formatBytes(usage.storage_bytes)}`,
    },
    { icon: Layers, label: 'Векторизирани чънка', value: usage.chunks },
    { icon: MessagesSquare, label: 'Чатове', value: usage.chats },
    { icon: MessageCircleQuestion, label: 'Зададени въпроса', value: usage.questions },
    {
      icon: Timer,
      label: 'Средно време за отговор',
      value: usage.avg_answer_seconds === null ? '—' : `${usage.avg_answer_seconds.toFixed(1)} с`,
    },
  ];

  return (
    <div className="docs-page">
      <div className="section-head">
        <div>
          <h2 className="card-title">Вашето използване</h2>
          <p className="card-desc">От базата данни, само вашите документи и чатове</p>
        </div>
        <button type="button" className="btn btn-outline" onClick={load} disabled={loading}>
          <RefreshCw size={16} className={loading ? 'spin' : ''} />
          <span>Обнови</span>
        </button>
      </div>
      {error && <div className="notice upload-status-banner error"><AlertTriangle size={18} /><span>{error}</span></div>}

      <StatTiles tiles={usageTiles} />

      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">Въпроси по дни</h2>
            <p className="card-desc">
              {weekTotal} въпроса за последните {usage.questions_per_day.length} дни
              {usage.last_question_at && ` · последен: ${formatDate(usage.last_question_at)}`}
            </p>
          </div>
          <div className="chip-row">
            <span className="tag tag-ok"><span className="tag-dot" />{answered} отговорени</span>
            {stopped > 0 && <span className="tag tag-warn"><span className="tag-dot" />{stopped} спрени</span>}
            {failed > 0 && <span className="tag tag-bad"><span className="tag-dot" />{failed} с грешка</span>}
          </div>
        </div>
        <div className="day-chart" role="img" aria-label="Брой въпроси по дни">
          {usage.questions_per_day.map((d) => (
            <div key={d.day} className="day-col" title={`${formatDay(d.day)}: ${d.count} въпроса`}>
              <span className="day-tip">{d.count}</span>
              <div className="day-track">
                <div className="day-bar" style={{ height: `${(d.count / maxPerDay) * 100}%` }} />
              </div>
              <span className="day-label">{formatDay(d.day)}</span>
            </div>
          ))}
        </div>
      </section>

      <div className="section-head">
        <div>
          <h2 className="card-title">Качество на отговорите (MLflow)</h2>
          <p className="card-desc">
            Оценки от експеримента „{evaluation.experiment}“; общи за приложението, не за акаунта
          </p>
        </div>
        <div className="card-actions">
          {datasets.map((ds) => (
            <button
              key={ds}
              type="button"
              className={`select-chip ${ds === activeDataset ? 'active' : ''}`}
              onClick={() => setDataset(ds)}
            >
              {DATASET_LABELS[ds] ?? ds}
            </button>
          ))}
        </div>
      </div>

      {evaluation.error && (
        <div className="notice upload-status-banner warning">
          <FlaskConical size={18} />
          <span>{evaluation.error}</span>
        </div>
      )}

      {latest && (
        <StatTiles
          tiles={SCORE_TILES.map(({ key, label, icon }) => ({
            icon,
            label,
            value: pct(metric(latest, [key])),
            hint: <Delta now={metric(latest, [key])} before={metric(previous, [key])} />,
          }))}
        />
      )}

      {evaluation.available && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Runs</h2>
              <p className="card-desc">
                {datasetRuns.length} за този набор{latest && ` · последен пълен: ${latest.name}, ${latest.params.dataset_questions ?? '?'} въпроса, модел ${latest.params.llm_model ?? '?'}`}
              </p>
            </div>
            {evaluation.experiment_id && (
              <a
                className="btn btn-outline"
                href={`${evaluation.ui_url}/#/experiments/${evaluation.experiment_id}`}
                target="_blank"
                rel="noreferrer"
                title="Нужно е да работи `mlflow ui` на този адрес"
              >
                <ExternalLink size={16} />
                <span>Отвори в MLflow</span>
              </a>
            )}
          </div>
          <div className="table-wrap">
            <table className="stats-table">
              <thead>
                <tr>
                  <th>Run</th>
                  <th>Дата</th>
                  {RUN_COLUMNS.map((c) => <th key={c.label} className="num">{c.label}</th>)}
                  <th className="num">Времетраене</th>
                </tr>
              </thead>
              <tbody>
                {datasetRuns.map((r) => (
                  <tr key={r.run_id} className={r === latest ? 'row-latest' : ''}>
                    <td>
                      <a href={r.url} target="_blank" rel="noreferrer" className="run-link">{r.name}</a>
                      {!r.complete && <span className="tag tag-warn run-tag">непълен</span>}
                      {r.status !== 'FINISHED' && <span className="tag tag-bad run-tag">{r.status.toLowerCase()}</span>}
                      <div className="run-meta">
                        {[r.params.reranker && r.params.reranker !== 'none' ? 'rerank' : null,
                          r.params.chunk_overlap_ratio ? `overlap ${r.params.chunk_overlap_ratio}` : null,
                          r.params.top_k ? `top_k ${r.params.top_k}` : null,
                          r.params.judge_model ? `съдия ${r.params.judge_model.replace('openai:/', '')}` : null,
                        ].filter(Boolean).join(' · ')}
                      </div>
                    </td>
                    <td className="nowrap">{formatDate(r.start_time)}</td>
                    {RUN_COLUMNS.map((c) => <td key={c.label} className="num">{pct(metric(r, c.keys))}</td>)}
                    <td className="num nowrap">{formatDuration(r.duration_seconds)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
};
