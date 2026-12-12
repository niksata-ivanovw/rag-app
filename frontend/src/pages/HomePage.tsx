import React from 'react';
import { Link } from 'react-router-dom';
import { LogoWordmark } from '../components/Logo';
import './home.css';

/* The public page at "/" for visitors who aren't logged in: what Scrinium is, how it works, and the way in. */

const STEPS = [
  {
    title: 'Качете документите си',
    text: 'Word (.docx) или PDF файлове. Scrinium ги разделя на откъси по заглавия и теми и ги подготвя за търсене.',
  },
  {
    title: 'Задайте въпрос с обикновени думи',
    text: 'Във всички документи или само в избрани. Не е нужно да знаете точния израз в текста.',
  },
  {
    title: 'Проверете отговора',
    text: 'Под всеки отговор стоят откъсите, по които е написан, с името на файла и раздела.',
  },
];

export const HomePage: React.FC = () => (
  <div className="home">
    <header className="home-header home-wrap">
      <Link to="/" aria-label="Scrinium, начало">
        <LogoWordmark className="home-wordmark" />
      </Link>
      <div className="home-actions">
        <Link to="/login" className="btn btn-ghost btn-sm">
          Вход
        </Link>
        <Link to="/register" className="btn btn-primary btn-sm">
          Регистрация
        </Link>
      </div>
    </header>

    <main className="home-wrap">
      <section className="home-hero">
        <h1>Попитайте собствените си документи.</h1>
        <p className="home-lead">
          Качете Word и PDF файлове и задайте въпрос с обикновени думи. Scrinium отговаря по написаното в тях и
          показва откъде е взел отговора. Моделите работят локално, без външна AI услуга.
        </p>
        <div className="home-cta">
          <Link to="/register" className="btn btn-primary">
            Създайте акаунт
          </Link>
          <Link to="/login" className="home-link">
            Вече имам акаунт
          </Link>
        </div>
      </section>

      <section className="home-how" aria-labelledby="home-how-title">
        <h2 id="home-how-title">Как работи</h2>
        <ol className="home-steps">
          {STEPS.map((step) => (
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

export default HomePage;
