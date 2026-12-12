import type { Dictionary } from './bg';

/** The backend names an untitled chat in Bulgarian (chat_history.DEFAULT_TITLE): show it in the interface language */
export const chatTitle = (title: string, t: Dictionary): string => (title === 'Нов чат' ? t.common.newChat : title);
