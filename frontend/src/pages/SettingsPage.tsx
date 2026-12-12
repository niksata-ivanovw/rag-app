import React, { useCallback, useEffect, useState } from 'react';
import axios from 'axios';
import { Check, Loader2, LogOut } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/useAuth';
import { useRag } from '../context/useRag';
import { ConfirmModal } from '../components/ConfirmModal';
import { ModelPicker } from '../components/ModelPicker';
import { getTheme, setTheme, type Theme } from '../theme';
import { passwordProblem } from './authErrors';
import type { ModelsResponse, UserSettings } from '../types';

const PROMPT_MAX = 4000;

type Draft = Pick<UserSettings, 'top_k' | 'rerank_enabled' | 'system_prompt' | 'answer_model'>;

const toDraft = (s: UserSettings): Draft => ({
  top_k: s.top_k,
  rerank_enabled: s.rerank_enabled,
  system_prompt: s.system_prompt,
  answer_model: s.answer_model,
});

const detailOf = (err: unknown): string | null => {
  if (axios.isAxiosError(err) && typeof err.response?.data?.detail === 'string') return err.response.data.detail;
  return null;
};

const Switch: React.FC<{ checked: boolean; onChange: (value: boolean) => void; disabled?: boolean; label: string }> = ({
  checked,
  onChange,
  disabled,
  label,
}) => (
  <button
    type="button"
    role="switch"
    aria-checked={checked}
    aria-label={label}
    className={`switch ${checked ? 'on' : ''}`}
    onClick={() => onChange(!checked)}
    disabled={disabled}
  >
    <span className="switch-knob" />
  </button>
);

export const SettingsPage: React.FC = () => {
  const { user, logout } = useAuth();
  const { sessions, deleteAllChats } = useRag();

  const [saved, setSaved] = useState<UserSettings | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [models, setModels] = useState<ModelsResponse | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveNotice, setSaveNotice] = useState<{ ok: boolean; text: string } | null>(null);

  const [theme, setThemeState] = useState<Theme>(getTheme);

  const [confirmChats, setConfirmChats] = useState(false);
  const [deletingChats, setDeletingChats] = useState(false);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [repeatPassword, setRepeatPassword] = useState('');
  const [passwordNotice, setPasswordNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);

  const [confirmingAccountDelete, setConfirmingAccountDelete] = useState(false);
  const [deletePassword, setDeletePassword] = useState('');
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deletingAccount, setDeletingAccount] = useState(false);

  const loadModels = useCallback(async () => {
    try {
      setModels(await api.getModels());
    } catch (err) {
      console.warn('Failed to load models:', err);
      setModels({ ollama_online: false, default_model: '', models: [] });
    }
  }, []);

  useEffect(() => {
    let active = true;
    api
      .getSettings()
      .then((s) => {
        if (!active) return;
        setSaved(s);
        setDraft(toDraft(s));
      })
      .catch((err) => {
        console.warn('Failed to load settings:', err);
        if (active) setLoadFailed(true);
      });
    // deferred so the state update doesn't happen synchronously inside the effect
    const models = setTimeout(loadModels, 0);
    return () => {
      active = false;
      clearTimeout(models);
    };
  }, [loadModels]);

  const dirty = Boolean(saved && draft && JSON.stringify(toDraft(saved)) !== JSON.stringify(draft));

  const change = (patch: Partial<Draft>) => {
    setDraft((prev) => (prev ? { ...prev, ...patch } : prev));
    setSaveNotice(null);
  };

  const onSave = async () => {
    if (!saved || !draft) return;
    const before = toDraft(saved);
    const changes = Object.fromEntries(
      (Object.keys(draft) as (keyof Draft)[]).filter((k) => draft[k] !== before[k]).map((k) => [k, draft[k]])
    );
    setSaving(true);
    try {
      const updated = await api.updateSettings(changes);
      setSaved(updated);
      setDraft(toDraft(updated));
      setSaveNotice({ ok: true, text: 'Запазено. Важи от следващия въпрос.' });
    } catch (err) {
      const conflict = axios.isAxiosError(err) && err.response?.status === 409;
      setSaveNotice({
        ok: false,
        text: conflict
          ? 'Избраният модел не е инсталиран. Инсталирайте го и опитайте пак.'
          : (detailOf(err) ?? 'Настройките не можаха да се запазят.'),
      });
      if (conflict) loadModels();
    } finally {
      setSaving(false);
    }
  };

  const chooseTheme = (value: Theme) => {
    setTheme(value);
    setThemeState(value);
  };

  const confirmDeleteChats = async () => {
    setDeletingChats(true);
    await deleteAllChats();
    setDeletingChats(false);
    setConfirmChats(false);
  };

  const onChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordNotice(null);
    const problem = passwordProblem(newPassword);
    if (problem) return setPasswordNotice({ ok: false, text: problem });
    if (newPassword !== repeatPassword) return setPasswordNotice({ ok: false, text: 'Паролите не съвпадат.' });
    setChangingPassword(true);
    try {
      await api.changePassword(currentPassword, newPassword);
      setCurrentPassword('');
      setNewPassword('');
      setRepeatPassword('');
      setPasswordNotice({ ok: true, text: 'Паролата е сменена.' });
    } catch (err) {
      const wrong = axios.isAxiosError(err) && err.response?.status === 400;
      setPasswordNotice({ ok: false, text: wrong ? 'Текущата парола е грешна.' : 'Паролата не можа да се смени. Опитайте пак.' });
    } finally {
      setChangingPassword(false);
    }
  };

  const onDeleteAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setDeleteError(null);
    setDeletingAccount(true);
    try {
      await api.deleteAccount(deletePassword);
      logout(); // the route guard sends the user to the login page
    } catch (err) {
      const wrong = axios.isAxiosError(err) && err.response?.status === 400;
      setDeleteError(wrong ? 'Паролата е грешна.' : 'Акаунтът не можа да се изтрие. Опитайте пак.');
      setDeletingAccount(false);
    }
  };

  const promptLeft = draft ? PROMPT_MAX - draft.system_prompt.length : PROMPT_MAX;
  const promptIsDefault = Boolean(saved && draft && draft.system_prompt.trim() === saved.default_system_prompt);

  return (
    <div className="settings-page">
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">Търсене и отговори</h2>
            <p className="card-desc">Важат за вашия акаунт и за всичките ви чатове.</p>
          </div>
        </div>

        {loadFailed && (
          <div className="upload-status-banner error" role="alert">
            <span className="status-content">Настройките не можаха да се заредят. Проверете връзката със сървъра.</span>
          </div>
        )}
        {!draft && !loadFailed && <p className="setting-desc">Зареждане…</p>}

        {saved && draft && (
          <>
            <div className="setting-row">
              <div className="setting-text">
                <div className="setting-name">Откъси за всеки въпрос</div>
                <p className="setting-desc">
                  Колко откъса от документите получава моделът. Повече откъси дават по-пълен контекст, но и по-бавен и по-размит отговор.
                </p>
              </div>
              <div className="setting-control range-control">
                <input
                  type="range"
                  min={1}
                  max={10}
                  value={draft.top_k}
                  onChange={(e) => change({ top_k: Number(e.target.value) })}
                  aria-label="Откъси за всеки въпрос"
                />
                <span className="range-value">{draft.top_k}</span>
              </div>
            </div>

            <div className="setting-row">
              <div className="setting-text">
                <div className="setting-name">Преподреждане на откъсите</div>
                <p className="setting-desc">
                  Втори модел подрежда намерените откъси по това колко отговарят на въпроса. Подрежда по-точно, но търсенето става по-бавно и ползва повече памет.
                  {!saved.rerank_available && ' Сървърът е стартиран без преподреждане (RERANK_ENABLED=0), затова превключвателят няма ефект.'}
                </p>
              </div>
              <div className="setting-control">
                <Switch
                  checked={draft.rerank_enabled && saved.rerank_available}
                  onChange={(value) => change({ rerank_enabled: value })}
                  disabled={!saved.rerank_available}
                  label="Преподреждане на откъсите"
                />
              </div>
            </div>

            <div className="setting-row stacked">
              <div className="setting-text">
                <div className="setting-name">Указания към модела (системен промпт)</div>
                <p className="setting-desc">
                  С този текст моделът започва всеки отговор. Променете го, за да смените езика, стила или формата на отговорите.
                  Правилото да се отговаря само по откъсите от документите е в отделна инструкция, която не се променя оттук.
                </p>
              </div>
              <textarea
                className="form-input setting-textarea"
                value={draft.system_prompt}
                maxLength={PROMPT_MAX}
                rows={6}
                onChange={(e) => change({ system_prompt: e.target.value })}
                aria-label="Системен промпт"
              />
              <div className="prompt-foot">
                <span className="form-hint">
                  {promptIsDefault ? 'Стандартният промпт.' : 'Собствен промпт.'} Остават {promptLeft} символа.
                </span>
                {!promptIsDefault && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => change({ system_prompt: saved.default_system_prompt })}
                  >
                    Върни стандартния
                  </button>
                )}
              </div>
            </div>

            <div className="setting-row stacked">
              <div className="setting-text">
                <div className="setting-name">Модел за отговорите</div>
                <p className="setting-desc">
                  Работи локално през Ollama. Големите модели изискват повече видеопамет и отговарят по-бавно.
                </p>
              </div>
              <ModelPicker
                models={models}
                selected={draft.answer_model}
                onSelect={(name) => change({ answer_model: name })}
                onInstalled={async (name) => {
                  await loadModels();
                  change({ answer_model: name });
                }}
              />
            </div>

            <div className="settings-actions">
              <button type="button" className="btn btn-primary" onClick={onSave} disabled={!dirty || saving}>
                {saving ? <Loader2 size={16} className="spin" /> : <Check size={16} />}
                <span>Запази</span>
              </button>
              {dirty && !saving && <span className="setting-desc">Има незапазени промени.</span>}
              {saveNotice && (
                <span className={`setting-notice ${saveNotice.ok ? 'ok' : 'bad'}`} role="status">
                  {saveNotice.text}
                </span>
              )}
            </div>
          </>
        )}
      </section>

      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">Външен вид</h2>
            <p className="card-desc">Запазва се само в този браузър.</p>
          </div>
        </div>
        <div className="setting-row">
          <div className="setting-text">
            <div className="setting-name">Тема</div>
          </div>
          <div className="setting-control chip-row">
            {(['light', 'dark'] as Theme[]).map((value) => (
              <button
                key={value}
                type="button"
                className={`select-chip ${theme === value ? 'active' : ''}`}
                onClick={() => chooseTheme(value)}
                aria-pressed={theme === value}
              >
                {value === 'light' ? 'Светла' : 'Тъмна'}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">Чатове</h2>
            <p className="card-desc">{sessions.length === 0 ? 'Нямате чатове.' : `Имате ${sessions.length} чата.`}</p>
          </div>
        </div>
        <div className="setting-row">
          <div className="setting-text">
            <div className="setting-name">Изтриване на всички чатове</div>
            <p className="setting-desc">Документите ви не се пипат.</p>
          </div>
          <div className="setting-control">
            <button type="button" className="btn btn-danger btn-sm" onClick={() => setConfirmChats(true)} disabled={sessions.length === 0}>
              Изтрий чатовете
            </button>
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">Акаунт</h2>
            <p className="card-desc">{user?.email}</p>
          </div>
          <div className="card-actions">
            <button type="button" className="btn btn-outline btn-sm" onClick={logout}>
              <LogOut size={15} />
              <span>Изход</span>
            </button>
          </div>
        </div>

        <form className="setting-row stacked" onSubmit={onChangePassword} noValidate>
          <div className="setting-name">Смяна на паролата</div>
          <div className="password-fields">
            <input
              className="form-input"
              type="password"
              autoComplete="current-password"
              placeholder="Текуща парола"
              aria-label="Текуща парола"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
            />
            <input
              className="form-input"
              type="password"
              autoComplete="new-password"
              placeholder="Нова парола"
              aria-label="Нова парола"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
            <input
              className="form-input"
              type="password"
              autoComplete="new-password"
              placeholder="Повторете новата парола"
              aria-label="Повторете новата парола"
              value={repeatPassword}
              onChange={(e) => setRepeatPassword(e.target.value)}
            />
          </div>
          <div className="settings-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={changingPassword || !currentPassword || !newPassword || !repeatPassword}
            >
              {changingPassword && <Loader2 size={16} className="spin" />}
              <span>Смени паролата</span>
            </button>
            {passwordNotice && (
              <span className={`setting-notice ${passwordNotice.ok ? 'ok' : 'bad'}`} role="status">
                {passwordNotice.text}
              </span>
            )}
          </div>
        </form>

        <div className="setting-row stacked danger-zone">
          <div className="setting-text">
            <div className="setting-name">Изтриване на акаунта</div>
            <p className="setting-desc">
              Изтрива акаунта, всички качени документи (и файловете им), чатовете и настройките. Не може да се върне.
            </p>
          </div>
          {!confirmingAccountDelete ? (
            <div>
              <button type="button" className="btn btn-danger btn-sm" onClick={() => setConfirmingAccountDelete(true)}>
                Изтрий акаунта
              </button>
            </div>
          ) : (
            <form className="delete-account-form" onSubmit={onDeleteAccount}>
              <input
                className="form-input"
                type="password"
                autoComplete="current-password"
                placeholder="Въведете паролата си, за да потвърдите"
                aria-label="Парола за потвърждение"
                value={deletePassword}
                onChange={(e) => setDeletePassword(e.target.value)}
                autoFocus
              />
              <button type="submit" className="btn btn-danger" disabled={!deletePassword || deletingAccount}>
                {deletingAccount && <Loader2 size={16} className="spin" />}
                <span>Изтрий окончателно</span>
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setConfirmingAccountDelete(false);
                  setDeletePassword('');
                  setDeleteError(null);
                }}
                disabled={deletingAccount}
              >
                Отказ
              </button>
              {deleteError && <span className="setting-notice bad" role="alert">{deleteError}</span>}
            </form>
          )}
        </div>
      </section>

      <ConfirmModal
        isOpen={confirmChats}
        title="Изтриване на всички чатове"
        filename={`${sessions.length} чата`}
        message="Сигурни ли сте, че искате да изтриете всичките си чатове? Всички съобщения в тях ще бъдат изтрити."
        callout="Документите ви не се променят."
        confirmLabel="Изтрий чатовете"
        isDeleting={deletingChats}
        onConfirm={confirmDeleteChats}
        onCancel={() => setConfirmChats(false)}
      />
    </div>
  );
};
