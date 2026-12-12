import React from 'react';
import { setLanguage, useLanguage, useT, type Language } from '../i18n';

const LANGUAGES: { value: Language; label: string; name: string }[] = [
  { value: 'bg', label: 'BG', name: 'Български' },
  { value: 'en', label: 'EN', name: 'English' },
];

export const LanguageSwitch: React.FC = () => {
  const language = useLanguage();
  const t = useT();
  return (
    <div className="lang-switch" role="group" aria-label={t.common.language}>
      {LANGUAGES.map(({ value, label, name }) => (
        <button
          key={value}
          type="button"
          className={language === value ? 'active' : ''}
          onClick={() => setLanguage(value)}
          aria-pressed={language === value}
          title={name}
          lang={value}
        >
          {label}
        </button>
      ))}
    </div>
  );
};
