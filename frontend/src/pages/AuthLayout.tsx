import React from 'react';
import { Link } from 'react-router-dom';
import { LogoWordmark } from '../components/Logo';
import { useT } from '../i18n';
import { LanguageSwitch } from '../components/LanguageSwitch';

/** Centered card shared by the login and register pages */
export const AuthLayout: React.FC<{ title: string; subtitle: string; children: React.ReactNode }> = ({
  title,
  subtitle,
  children,
}) => {
  const t = useT();
  return (
  <div className="auth-page">
    <div className="auth-lang">
      <LanguageSwitch />
    </div>
    <div className="auth-card card">
      <div className="auth-brand">
        <Link to="/" aria-label={t.common.homeAria}>
          <LogoWordmark className="auth-wordmark" />
        </Link>
      </div>
      <h1 className="auth-title">{title}</h1>
      <p className="auth-subtitle">{subtitle}</p>
      {children}
    </div>
  </div>
  );
};
