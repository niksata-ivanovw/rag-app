export type Theme = 'light' | 'dark';

const THEME_KEY = 'rag_theme';

export const getTheme = (): Theme => (localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light');

export const applyTheme = (theme: Theme): void => {
  document.documentElement.dataset.theme = theme;
};

/** Saves the choice (per browser) and applies it */
export const setTheme = (theme: Theme): void => {
  localStorage.setItem(THEME_KEY, theme);
  applyTheme(theme);
};
