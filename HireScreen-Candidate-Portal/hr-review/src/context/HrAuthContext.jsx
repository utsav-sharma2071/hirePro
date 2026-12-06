import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { getMe, loginWithPassword } from '../api/hrApi.js';

const KEY_STORAGE = 'hrAdminKey';
const TOKEN_STORAGE = 'hrSessionToken';
const HrAuthContext = createContext(null);

export function HrAuthProvider({ children }) {
  const [auth, setAuth] = useState(null);
  const [user, setUser] = useState(null);
  const [authenticated, setAuthenticated] = useState(false);
  const [booting, setBooting] = useState(true);
  const [bootError, setBootError] = useState('');

  useEffect(() => {
    const savedToken = window.sessionStorage.getItem(TOKEN_STORAGE) || '';
    const savedKey = window.sessionStorage.getItem(KEY_STORAGE) || '';
    const candidateAuth = savedToken ? { token: savedToken } : savedKey ? { adminKey: savedKey } : null;
    if (!candidateAuth) {
      setBooting(false);
      return;
    }
    getMe(candidateAuth)
      .then((res) => {
        setAuth(candidateAuth);
        setUser(res.user);
        setAuthenticated(true);
      })
      .catch((err) => {
        window.sessionStorage.removeItem(TOKEN_STORAGE);
        window.sessionStorage.removeItem(KEY_STORAGE);
        setBootError(err.message || 'Saved HR session expired.');
      })
      .finally(() => setBooting(false));
  }, []);

  const signInWithPassword = useCallback(async (email, password) => {
    const res = await loginWithPassword(email, password);
    const nextAuth = { token: res.token };
    window.sessionStorage.removeItem(KEY_STORAGE);
    window.sessionStorage.setItem(TOKEN_STORAGE, res.token);
    setAuth(nextAuth);
    setUser(res.user);
    setAuthenticated(true);
    setBootError('');
    return res.user;
  }, []);

  const signIn = useCallback(async (rawKey) => {
    const trimmed = String(rawKey || '').trim();
    const nextAuth = { adminKey: trimmed };
    const res = await getMe(nextAuth);
    window.sessionStorage.removeItem(TOKEN_STORAGE);
    window.sessionStorage.setItem(KEY_STORAGE, trimmed);
    setAuth(nextAuth);
    setUser(res.user);
    setAuthenticated(true);
    setBootError('');
    return res.user;
  }, []);

  const signOut = useCallback(() => {
    window.sessionStorage.removeItem(TOKEN_STORAGE);
    window.sessionStorage.removeItem(KEY_STORAGE);
    setAuth(null);
    setUser(null);
    setAuthenticated(false);
  }, []);

  const isHrRole = user?.role === 'hr';

  return (
    <HrAuthContext.Provider
      value={{
        adminKey: auth,
        auth,
        user,
        isHrRole,
        authenticated,
        booting,
        bootError,
        signIn,
        signInWithPassword,
        signOut,
      }}
    >
      {children}
    </HrAuthContext.Provider>
  );
}

export function useHrAuth() {
  const ctx = useContext(HrAuthContext);
  if (!ctx) throw new Error('useHrAuth must be used inside HrAuthProvider');
  return ctx;
}
