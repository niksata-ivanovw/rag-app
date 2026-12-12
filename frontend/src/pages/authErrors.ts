import axios from 'axios';
import { tr } from '../i18n';

export const MIN_PASSWORD_LENGTH = 8;
// bcrypt on the backend only uses the first 72 bytes
export const MAX_PASSWORD_BYTES = 72;

/** Problem with a new password, or null if it is acceptable (same rules as the backend) */
export const passwordProblem = (password: string): string | null => {
  if (password.length < MIN_PASSWORD_LENGTH) return tr().auth.tooShort(MIN_PASSWORD_LENGTH);
  if (new TextEncoder().encode(password).length > MAX_PASSWORD_BYTES) {
    return tr().auth.tooLong;
  }
  return null;
};

/** Message, in the interface language, for a failed POST /auth/login or /auth/register */
export const authErrorMessage = (err: unknown, action: 'login' | 'register'): string => {
  if (!axios.isAxiosError(err)) return tr().auth.unexpected;
  if (!err.response) return tr().auth.noServer;

  const { status, data } = err.response;
  if (status === 401 && action === 'login') return tr().auth.wrongCredentials;
  if (status === 409) return tr().auth.exists;
  if (status === 422) {
    // FastAPI validation errors: [{loc: ['body', 'email'], msg: ...}, ...]
    const fields: string[] = Array.isArray(data?.detail)
      ? data.detail.map((d: { loc?: unknown[] }) => String(d.loc?.[d.loc.length - 1] ?? ''))
      : [];
    if (fields.includes('email') || fields.includes('username')) return tr().auth.badEmail;
    if (fields.includes('password')) {
      return tr().auth.passwordRange(MIN_PASSWORD_LENGTH, MAX_PASSWORD_BYTES);
    }
    return tr().auth.badData;
  }
  return tr().auth.serverError;
};
