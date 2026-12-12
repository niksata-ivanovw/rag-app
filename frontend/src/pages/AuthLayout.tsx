import React from 'react';
import { Link } from 'react-router-dom';
import { LogoWordmark } from '../components/Logo';

/** Centered card shared by the login and register pages */
export const AuthLayout: React.FC<{ title: string; subtitle: string; children: React.ReactNode }> = ({
  title,
  subtitle,
  children,
}) => (
  <div className="auth-page">
    <div className="auth-card card">
      <div className="auth-brand">
        <Link to="/" aria-label="Scrinium, начало">
          <LogoWordmark className="auth-wordmark" />
        </Link>
      </div>
      <h1 className="auth-title">{title}</h1>
      <p className="auth-subtitle">{subtitle}</p>
      {children}
    </div>
  </div>
);
