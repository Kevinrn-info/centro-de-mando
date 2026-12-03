import { api, type AuthState } from '../api';

const ERRORS: Record<string, string> = {
  denied: 'Cancelaste el acceso en Google.',
  not_allowed: 'Esa cuenta de Google no está autorizada. Añádela a CDM_AUTH_ALLOWED_EMAILS en .env.',
  state: 'El intento de inicio de sesión caducó o no coincide. Vuelve a intentarlo.',
  exchange: 'Google no confirmó el inicio de sesión. Revisa el registro del backend.',
  disabled: 'El login está desactivado (CDM_AUTH_ENABLED=false).',
  libraries: 'Faltan las librerías de Google en el backend.',
  client_secret: 'Falta o no es válido secrets/google_client_secret.json.',
  allowed_emails: 'No hay correos autorizados: define CDM_AUTH_ALLOWED_EMAILS en .env.',
};

const SETUP: Record<NonNullable<AuthState['problem']>, { text: string; cmd?: string }> = {
  libraries: {
    text: 'Instala las librerías de Google en el backend:',
    cmd: 'cd backend; .venv\\Scripts\\python -m pip install -r requirements-google.txt',
  },
  client_secret: {
    text: 'Crea un ID de cliente OAuth de tipo «Aplicación web» y guarda el JSON como',
    cmd: 'secrets\\google_client_secret.json',
  },
  allowed_emails: {
    text: 'Indica qué cuentas pueden entrar, en .env:',
    cmd: 'CDM_AUTH_ALLOWED_EMAILS=["tu-correo@gmail.com"]',
  },
};

function GoogleMark() {
  return (
    <svg className="google-mark" viewBox="0 0 48 48" aria-hidden>
      <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
      <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
      <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
    </svg>
  );
}

interface Props {
  problem: AuthState['problem'];
  error: string | null;
}

export function Login({ problem, error }: Props) {
  const setup = problem ? SETUP[problem] : null;

  return (
    <div className="login">
      <section className="login-card" aria-labelledby="login-title">
        <div className="login-scan" aria-hidden />
        <svg className="login-mark" viewBox="0 0 32 32" aria-hidden>
          <path d="M16 4 28 16 16 28 4 16Z" fill="none" stroke="var(--accent)" strokeWidth="1.6" />
          <path d="M16 10 22 16 16 22 10 16Z" fill="rgba(62,166,255,.18)" stroke="var(--accent-2)" strokeWidth="1.1" />
        </svg>
        <p className="login-kicker">acceso · sesión requerida</p>
        <h1 id="login-title">Centro de Mando</h1>
        <p className="login-sub">Calendario, tareas y notas. Entra con tu cuenta de Google para continuar y conectar Google Tasks y Calendar.</p>

        {error && (
          <div className="banner" role="alert">
            {/* hasOwn: un enlace con ?auth_error=__proto__ no debe colar Object.prototype y tumbar la pantalla. */}
            {Object.hasOwn(ERRORS, error) ? ERRORS[error] : 'No se pudo iniciar sesión. Inténtalo de nuevo.'}
          </div>
        )}

        {setup ? (
          <div className="login-setup">
            <span className="login-setup-label">configuración pendiente</span>
            <p>{setup.text}</p>
            {setup.cmd && <code>{setup.cmd}</code>}
            <p className="login-setup-foot">Guía completa: docs/integracion-google.md</p>
          </div>
        ) : (
          <a className="btn-google" href={api.loginUrl}>
            <GoogleMark />
            Continuar con Google
          </a>
        )}

        <p className="login-foot">
          Permisos: correo y nombre · Google Tasks · eventos de Calendar. El token se guarda solo en tu equipo.
        </p>
      </section>
    </div>
  );
}
