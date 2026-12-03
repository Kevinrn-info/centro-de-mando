import { useCallback, useEffect, useRef, useState } from 'react';
import { api, UNAUTHORIZED_EVENT, type AuthState } from './api';
import App from './App';
import { Login } from './components/Login';

/** ?auth_error=… que deja el backend al volver de Google (se limpia de la URL tras leerlo). */
const readAuthError = () => new URL(window.location.href).searchParams.get('auth_error');

export function AuthGate() {
  const [auth, setAuth] = useState<AuthState | null>(null);
  const [failed, setFailed] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error] = useState(readAuthError);

  useEffect(() => {
    const url = new URL(window.location.href);
    if (url.searchParams.has('auth_error')) {
      url.searchParams.delete('auth_error');
      window.history.replaceState(null, '', url.pathname + url.search + url.hash);
    }
  }, []);

  // Varias peticiones con 401 a la vez emiten varios eventos: se comparte una sola consulta a /auth/me.
  const inflight = useRef<Promise<void> | null>(null);
  const check = useCallback((): Promise<void> => {
    if (inflight.current) return inflight.current;
    const p = (async () => {
      try {
        setAuth(await api.me());
        setFailed(false);
      } catch {
        setFailed(true);
      } finally {
        inflight.current = null;
      }
    })();
    inflight.current = p;
    return p;
  }, []);

  useEffect(() => {
    void check();
    const onUnauthorized = () => void check();
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [check]);

  useEffect(() => {
    if (!notice) return;
    const id = window.setTimeout(() => setNotice(null), 4000);
    return () => window.clearTimeout(id);
  }, [notice]);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      setNotice('No se pudo cerrar la sesión. Inténtalo de nuevo.');
    } finally {
      await check();
    }
  }, [check]);

  if (failed && !auth) {
    return (
      <div className="login">
        <div className="banner">
          No se pudo conectar con la API. ¿Está corriendo el backend?{' '}
          <button className="btn" onClick={() => void check()}>
            Reintentar
          </button>
        </div>
      </div>
    );
  }
  if (!auth)
    return (
      <div className="login" aria-busy="true">
        <p className="login-loading" role="status">
          Conectando…
        </p>
      </div>
    );
  if (!auth.authenticated) return <Login problem={auth.problem} error={error} />;
  return (
    <>
      <App user={auth.enabled ? auth.user : null} onLogout={auth.enabled ? logout : undefined} />
      {notice && (
        <div className="toast" role="alert">
          {notice}
        </div>
      )}
    </>
  );
}
