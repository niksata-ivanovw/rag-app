import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  FileText, Layers, MessagesSquare, MessageCircleQuestion, Timer,
  Target, ShieldCheck, Search, Crosshair, RefreshCw, ExternalLink, FlaskConical, AlertTriangle,
  type LucideIcon,
} from 'lucide-react';
import api from '../api/client';
import type { EvalRun, EvalStats, StatisticsResponse } from '../types';
import { useT } from '../i18n';
import type { Dictionary } from '../i18n/bg';

/** MLflow metrics shown as tiles, in this order; scores are 0..1 and shown as % */
const SCORE_TILES: { key: string; label: 'correctness' | 'faithfulness' | 'hitAtK' | 'precision'; icon: LucideIcon }[] = [
  { key: 'correctness', label: 'correctness', icon: Target },
  { key: 'faithfulness', label: 'faithfulness', icon: ShieldCheck },
  { key: 'retrieval_hit_at_k', label: 'hitAtK', icon: Search },
  { key: 'context_precision', label: 'precision', icon: Crosshair },
];

/** Columns of the runs table; old runs logged "answer_relevance", newer "answer_relevancy" */
const RUN_COLUMNS: { label: 'correctness' | 'colFaithfulness' | 'colRelevance' | 'colContext' | null; keys: string[] }[] = [
  { label: 'correctness', keys: ['correctness'] },
  { label: 'colFaithfulness', keys: ['faithfulness'] },
  { label: 'colRelevance', keys: ['answer_relevancy', 'answer_relevance'] },
  { label: 'colContext', keys: ['context_precision'] },
  { label: null, keys: ['retrieval_hit_at_k'] }, // "hit@k" in every language
];

/** MLflow problems come from the backend as a code, so they can be shown in either language */
const evaluationMessage = ({ error_code, error, experiment }: EvalStats, t: Dictionary): string => {
  if (error_code === 'no_database') return t.stats.noDatabase;
  if (error_code === 'no_runs') return t.stats.noRuns(experiment);
  return t.stats.unavailable(error ?? '');
};

const DATASET_LABELS: Record<string, string> = { bg: 'Български', mini_wikipedia: 'English (mini Wikipedia)' };

const metric = (run: EvalRun | undefined, keys: string[]): number | undefined => {
  for (const k of keys) if (run?.metrics[k] !== undefined) return run.metrics[k];
  return undefined;
};
const pct = (v: number | undefined) => (v === undefined ? '—' : `${Math.round(v * 100)}%`);
const formatBytes = (b: number) =>
  b < 1024 * 1024 ? `${(b / 1024).toFixed(0)} KB` : `${(b / 1024 / 1024).toFixed(1)} MB`;
const formatDuration = (s: number | null, t: Dictionary) => {
  if (s === null) return '—';
  const m = Math.round(s / 60);
  return m < 60 ? t.stats.minutes(m) : t.stats.hours(Math.floor(m / 60), m % 60);
};
const formatDate = (iso: string, locale: string) => new Date(iso).toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
const formatDay = (day: string, locale: string) => new Date(`${day}T00:00:00`).toLocaleDateString(locale, { day: 'numeric', month: 'short' });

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
  const t = useT();
  if (now === undefined || before === undefined) return null;
  const d = Math.round((now - before) * 100);
  if (d === 0) return <span className="delta" title={t.stats.vsPrevious}>{t.stats.noChange}</span>;
  return (
    <span className={`delta ${d > 0 ? 'delta-up' : 'delta-down'}`} title={t.stats.pointsVsPrevious}>
      {d > 0 ? '▲' : '▼'} {Math.abs(d)} {t.stats.points(Math.abs(d))}
    </span>
  );
};

export const StatisticsPage: React.FC = () => {
  const t = useT();
  const [data, setData] = useState<StatisticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed_, setFailed] = useState(false);
  const [dataset, setDataset] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setFailed(false);
    try {
      setData(await api.getStatistics());
    } catch {
      setFailed(true);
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
      .catch(() => active && setFailed(true))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  const error = failed_ ? t.stats.loadFailed : null;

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
            <p>{error ?? t.stats.loading}</p>
            {error && <button type="button" className="btn btn-outline" onClick={load}>{t.stats.retry}</button>}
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
      label: t.stats.documents,
      value: usage.documents,
      hint: `${formatBytes(usage.storage_bytes)}`,
    },
    { icon: Layers, label: t.stats.chunks, value: usage.chunks },
    { icon: MessagesSquare, label: t.stats.chats, value: usage.chats },
    { icon: MessageCircleQuestion, label: t.stats.questions, value: usage.questions },
    {
      icon: Timer,
      label: t.stats.avgTime,
      value: usage.avg_answer_seconds === null ? '—' : t.stats.seconds(usage.avg_answer_seconds.toFixed(1)),
    },
  ];

  return (
    <div className="docs-page">
      <div className="section-head section-head-center">
        <h2 className="card-title">{t.stats.usage}</h2>
        <button type="button" className="btn btn-outline" onClick={load} disabled={loading}>
          <RefreshCw size={16} className={loading ? 'spin' : ''} />
          <span>{t.common.refresh}</span>
        </button>
      </div>
      {error && <div className="notice upload-status-banner error"><AlertTriangle size={18} /><span>{error}</span></div>}

      <StatTiles tiles={usageTiles} />

      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">{t.stats.perDay}</h2>
            <p className="card-desc">
              {t.stats.weekTotal(weekTotal, usage.questions_per_day.length)}
              {usage.last_question_at && ` · ${t.stats.last(formatDate(usage.last_question_at, t.locale))}`}
            </p>
          </div>
          <div className="chip-row">
            <span className="tag tag-ok"><span className="tag-dot" />{t.stats.answered(answered)}</span>
            {stopped > 0 && <span className="tag tag-warn"><span className="tag-dot" />{t.stats.stopped(stopped)}</span>}
            {failed > 0 && <span className="tag tag-bad"><span className="tag-dot" />{t.stats.failed(failed)}</span>}
          </div>
        </div>
        <div className="day-chart" role="img" aria-label={t.stats.perDayAria}>
          {usage.questions_per_day.map((d) => (
            <div key={d.day} className="day-col" title={t.stats.dayTitle(formatDay(d.day, t.locale), d.count)}>
              <span className="day-tip">{d.count}</span>
              <div className="day-track">
                <div className="day-bar" style={{ height: `${(d.count / maxPerDay) * 100}%` }} />
              </div>
              <span className="day-label">{formatDay(d.day, t.locale)}</span>
            </div>
          ))}
        </div>
      </section>

      <div className="section-head">
        <div>
          <h2 className="card-title">{t.stats.quality}</h2>
          <p className="card-desc">
            {t.stats.qualityDesc}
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

      {evaluation.error_code && (
        <div className="notice upload-status-banner warning">
          <FlaskConical size={18} />
          <span>{evaluationMessage(evaluation, t)}</span>
        </div>
      )}

      {latest && (
        <StatTiles
          tiles={SCORE_TILES.map(({ key, label, icon }) => ({
            icon,
            label: t.stats[label],
            value: pct(metric(latest, [key])),
            hint: <Delta now={metric(latest, [key])} before={metric(previous, [key])} />,
          }))}
        />
      )}

      {evaluation.available && (
        <section className="card">
          <div className="card-head card-head-center">
            <div>
              <h2 className="card-title">Runs</h2>
            </div>
            {evaluation.experiment_id && (
              <a
                className="btn btn-outline"
                href={`${evaluation.ui_url}/#/experiments/${evaluation.experiment_id}`}
                target="_blank"
                rel="noreferrer"
                title={t.stats.needsUi}
              >
                <ExternalLink size={16} />
                <span>{t.stats.openMlflow}</span>
              </a>
            )}
          </div>
          <div className="table-wrap">
            <table className="stats-table">
              <thead>
                <tr>
                  <th>Run</th>
                  <th>{t.stats.date}</th>
                  {RUN_COLUMNS.map((c) => <th key={c.keys[0]} className="num">{c.label ? t.stats[c.label] : 'hit@k'}</th>)}
                  <th className="num">{t.stats.duration}</th>
                </tr>
              </thead>
              <tbody>
                {datasetRuns.map((r) => (
                  <tr key={r.run_id} className={r === latest ? 'row-latest' : ''}>
                    <td>
                      <a href={r.url} target="_blank" rel="noreferrer" className="run-link">{r.name}</a>
                      {!r.complete && <span className="tag tag-warn run-tag">{t.stats.incomplete}</span>}
                      {r.status !== 'FINISHED' && <span className="tag tag-bad run-tag">{r.status.toLowerCase()}</span>}
                      <div className="run-meta">
                        {[r.params.reranker && r.params.reranker !== 'none' ? 'rerank' : null,
                          r.params.chunk_overlap_ratio ? `overlap ${r.params.chunk_overlap_ratio}` : null,
                          r.params.top_k ? `top_k ${r.params.top_k}` : null,
                          r.params.judge_model ? t.stats.judge(r.params.judge_model.replace('openai:/', '')) : null,
                        ].filter(Boolean).join(' · ')}
                      </div>
                    </td>
                    <td className="nowrap">{formatDate(r.start_time, t.locale)}</td>
                    {RUN_COLUMNS.map((c) => <td key={c.keys[0]} className="num">{pct(metric(r, c.keys))}</td>)}
                    <td className="num nowrap">{formatDuration(r.duration_seconds, t)}</td>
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
