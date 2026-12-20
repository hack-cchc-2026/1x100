import { useEffect, useState, type FormEvent } from "react";
import App from "./App";
import {
  buildEntrySections,
  type DemoOptions,
  type Identity,
} from "./lib/accessUi";

export type { DemoOptions, Identity };

const cache = "aguila_offline_identity";

function readCachedIdentity(): Identity | null {
  try {
    // La identidad demo vive en sessionStorage: desaparece al cerrar la pestaña.
    const saved = sessionStorage.getItem(cache) ?? localStorage.getItem(cache);
    return saved ? (JSON.parse(saved) as Identity) : null;
  } catch {
    return null;
  }
}

function forgetIdentity() {
  localStorage.removeItem(cache);
  sessionStorage.removeItem(cache);
}

// Borra la copia offline de invitados anteriores (IndexedDB no se borra sola al cerrar).
async function dropGuestStores(keep = "") {
  try {
    const list = await indexedDB.databases();
    for (const db of list) {
      if (db.name?.includes(":demo-invitado-") && (!keep || !db.name.includes(keep))) {
        indexedDB.deleteDatabase(db.name);
      }
    }
  } catch { /* navegador sin indexedDB.databases(): no hay nada que limpiar */ }
}

export function DemoBanner() {
  return (
    <div className="banner warn demo-banner" role="note">
      Modo demo, datos ficticios
    </div>
  );
}

export default function AccessGate({ onGoLanding }: { onGoLanding?: () => void } = {}) {
  const [user, setUser] = useState<Identity | null>(null);
  const [message, setMessage] = useState("Verificando acceso…");
  const [demo, setDemo] = useState<DemoOptions | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function identify() {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 4000);
    try {
      const response = await fetch("/api/v1/auth/me", {
        cache: "no-store",
        signal: controller.signal,
      });
      if (!response.ok) {
        forgetIdentity();
        setMessage(
          response.status === 403
            ? "Sin permiso para esta obra."
            : "Ingresa con tu correo y contraseña para continuar."
        );
        return;
      }
      const identity: Identity = await response.json();
      forgetIdentity();
      (identity.demo ? sessionStorage : localStorage).setItem(cache, JSON.stringify(identity));
      if (identity.demo) void dropGuestStores(identity.actor_id);
      setUser(identity);
    } catch {
      // La identidad local permite retomar la captura tras cerrar/reabrir sin red o con lie-fi.
      // La API vuelve a comprobar la cookie al sincronizar.
      const saved = readCachedIdentity();
      if (saved) setUser(saved);
      else setMessage("Conéctate para iniciar la sesión.");
    } finally {
      window.clearTimeout(timer);
    }
  }

  useEffect(() => {
    void identify();
    // Sin AGUILA_DEMO_LOGIN el servidor responde 404 y solo se muestra el Login real.
    fetch("/api/v1/auth/demo", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((options: DemoOptions | null) => setDemo(options?.enabled ? options : null))
      .catch(() => setDemo(null));
  }, []);

  async function demoEnter(path: string, body?: object) {
    if (submitting) return;
    setSubmitting(true);
    setMessage("Abriendo entorno de demostración…");
    try {
      const result = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body ?? {}),
      });
      if (result.ok) {
        await identify();
      } else {
        setMessage(
          result.status === 503
            ? "Autenticación sin configurar o no disponible."
            : "No se pudo entrar a la demo."
        );
      }
    } catch {
      setMessage("Revisa tu conexión para abrir la demo.");
    } finally {
      setSubmitting(false);
    }
  }

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setMessage("Validando credenciales…");
    const credentials = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const result = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(credentials),
      });
      if (result.ok) {
        await identify();
      } else if (result.status === 401 || result.status === 403) {
        setMessage("Correo o contraseña incorrectos, o sin acceso a esta obra.");
      } else {
        setMessage(
          result.status === 503
            ? "Autenticación sin configurar o no disponible."
            : "No se pudo iniciar sesión."
        );
      }
    } catch {
      setMessage("Revisa tu conexión.");
    } finally {
      setSubmitting(false);
    }
  }

  async function logout() {
    try {
      const result = await fetch("/api/v1/auth/logout", { method: "POST" });
      if (!result.ok) throw new Error();
      forgetIdentity();
      if (user?.demo) await dropGuestStores();
      window.location.reload();
    } catch {
      if (user?.demo) {
        forgetIdentity();
        await dropGuestStores();
        window.location.reload();
        return;
      }
      window.alert("Conéctate para cerrar la sesión.");
    }
  }

  if (user) {
    return <App identity={user} onLogout={logout} onGoLanding={onGoLanding} />;
  }

  const entry = buildEntrySections(demo);
  const defaultDemoAction = () => {
    if (demo?.guest) {
      return demoEnter("/api/v1/auth/guest");
    }
    const preferred =
      demo?.accounts.find((a) => a.account === "inspector") ?? demo?.accounts[0];
    if (preferred) {
      return demoEnter("/api/v1/auth/demo-login", { account: preferred.account });
    }
    return Promise.resolve();
  };

  return (
    <main className="role-gate">
      <div className="role-gate-inner">
        <div className="role-gate-brand">
          <div className="role-gate-logo" aria-hidden="true">
            <img
              src="/icon-aguila.svg"
              alt=""
              width={56}
              height={56}
              className="brand-mark-img"
            />
          </div>
          <div>
            <h1 className="role-gate-title">Águila</h1>
            <p className="role-gate-subtitle">Acceso seguro a obra</p>
          </div>
        </div>

        <section className="card" aria-labelledby="login-title">
          <h2 id="login-title">Iniciar sesión</h2>
          <p role="status" aria-live="polite" className="muted-text" style={{ marginTop: 0 }}>
            {message}
          </p>
          <form onSubmit={login}>
            <div className="field">
              <label htmlFor="auth-email">Correo</label>
              <input
                id="auth-email"
                type="email"
                name="email"
                autoComplete="username"
                defaultValue={entry.emailDefaultValue}
                disabled={submitting}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="auth-password">Contraseña</label>
              <input
                id="auth-password"
                type="password"
                name="password"
                autoComplete="current-password"
                disabled={submitting}
                required
              />
            </div>
            <button
              type="submit"
              className="btn btn-primary btn-block"
              style={{ minHeight: 54 }}
              disabled={submitting}
            >
              {submitting ? "Iniciando sesión…" : "Iniciar sesión"}
            </button>
          </form>
        </section>

        {entry.showDemo && demo && (
          <>
            <div className="auth-divider" role="separator" aria-label="o">
              <span>o · Acceso rápido</span>
            </div>

            <section className="card demo-access-card" aria-labelledby="demo-access-title">
              <h2 id="demo-access-title">Probar como demo</h2>
              <p className="muted-text" style={{ marginTop: 0 }}>
                Explora una inspección guiada con datos de prueba, sin crear cuenta.
              </p>

              <button
                type="button"
                className="btn btn-block"
                style={{ minHeight: 54 }}
                disabled={submitting}
                onClick={() => void defaultDemoAction()}
              >
                {submitting ? "Abriendo demo…" : "Probar como demo"}
              </button>

              {demo.accounts.length > 0 && (
                <div className="demo-secondary-actions" aria-label="Roles de demo disponibles">
                  <span className="muted-text" style={{ fontSize: "0.84rem" }}>
                    También puedes entrar con perfil demo asignado:
                  </span>
                  <div className="demo-role-pills">
                    {demo.accounts.map((item) => (
                      <button
                        key={item.account}
                        type="button"
                        className="btn btn-compact btn-ghost"
                        disabled={submitting}
                        onClick={() =>
                          void demoEnter("/api/v1/auth/demo-login", { account: item.account })
                        }
                      >
                        {item.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <p className="muted-text" style={{ marginBottom: 0, marginTop: 10, fontSize: "0.84rem" }}>
                Entorno aislado sobre obra sintética {demo.site_id}. Los avisos externos a
                Telegram quedan bloqueados y la sesión de invitado se borra al cerrar el navegador.
              </p>
            </section>
          </>
        )}

        <div className="role-gate-footer">
          <p className="role-gate-note">Águila · Visión de altura para la obra</p>
          {onGoLanding && (
            <button type="button" className="back-landing-btn" onClick={onGoLanding}>
              Volver a la portada
            </button>
          )}
        </div>
      </div>
    </main>
  );
}
