import React from 'react';
import { Link } from 'react-router-dom';
import { LogoWordmark } from '../components/Logo';
import './home.css';
import { useT } from '../i18n';
import { LanguageSwitch } from '../components/LanguageSwitch';

/* The public page at "/" for visitors who aren't logged in: what Scrinium is, how it works, and the way in. */

export const HomePage: React.FC = () => {
  const t = useT();
  return (
  <div className="home">
    <header className="home-header home-wrap">
      <Link to="/" aria-label={t.common.homeAria}>
        <LogoWordmark className="home-wordmark" />
      </Link>
      <div className="home-actions">
        <LanguageSwitch />
        <Link to="/login" className="btn btn-ghost btn-sm">
          {t.common.login}
        </Link>
        <Link to="/register" className="btn btn-primary btn-sm">
          {t.common.register}
        </Link>
      </div>
    </header>

    <main className="home-wrap">
      <section className="home-hero">
        <h1>{t.home.headline}</h1>
        <p className="home-lead">
          {t.home.lead}
        </p>
        <div className="home-cta">
          <Link to="/register" className="btn btn-primary">
            {t.home.createAccount}
          </Link>
          <Link to="/login" className="home-link">
            {t.home.haveAccount}
          </Link>
        </div>
      </section>

      <section className="home-how" aria-labelledby="home-how-title">
        <h2 id="home-how-title">{t.home.how}</h2>
        <ol className="home-steps">
          {t.home.steps.map((step) => (
            <li key={step.title}>
              <h3>{step.title}</h3>
              <p>{step.text}</p>
            </li>
          ))}
        </ol>
      </section>
    </main>
  </div>
  );
};

export default HomePage;
