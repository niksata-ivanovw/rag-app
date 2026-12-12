import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { AlertCircle, Loader2, LogIn } from 'lucide-react';
import { useAuth } from '../context/useAuth';
import { AuthLayout } from './AuthLayout';
import { authErrorMessage } from './authErrors';
import { useT } from '../i18n';

export const LoginPage: React.FC = () => {
  const t = useT();
  const { login } = useAuth();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      // On success the token is saved and the route guard redirects into the app
      await login(email, password);
    } catch (err) {
      setError(authErrorMessage(err, 'login'));
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout title={t.common.login} subtitle={t.auth.loginSubtitle}>
      <form className="auth-form" onSubmit={onSubmit} noValidate>
        <label className="form-field">
          <span className="form-label">{t.common.email}</span>
          <input
            className="form-input"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoFocus
          />
        </label>
        <label className="form-field">
          <span className="form-label">{t.common.password}</span>
          <input
            className="form-input"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>

        {error && (
          <div className="upload-status-banner error" role="alert">
            <AlertCircle size={18} className="status-icon" />
            <span className="status-content">{error}</span>
          </div>
        )}

        <button type="submit" className="btn btn-primary auth-submit" disabled={submitting || !email || !password}>
          {submitting ? <Loader2 size={18} className="spin" /> : <LogIn size={18} />}
          {t.common.login}
        </button>
      </form>

      <p className="auth-switch">
        {t.auth.noAccount}{' '}
        <Link to="/register" state={location.state}>
          {t.auth.signUp}
        </Link>
      </p>
    </AuthLayout>
  );
};

export default LoginPage;
