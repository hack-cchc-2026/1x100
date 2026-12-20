import { useEffect, useState, type FormEvent } from "react";
import App from "./App";

export type Identity = {
  development?: boolean;
  actor_id?: string;
  role?: "INSPECTOR" | "SITE_MANAGER" | "QUALITY_LEAD";
  site_id: string;
  // Solo con AGUILA_DEMO_LOGIN=true en el servidor: cuenta demo o invitado.
  demo?: boolean;
  demo_data_version?: string;
};

type DemoOptions = {
  enabled: boolean;
  site_id: string;
  accounts: { account: string; label: string; email: string }[];
  guest: boolean;
};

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
        setMessage(response.status === 403 ? "Sin permiso para esta obra." : "Inicia sesión para continuar.");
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
    // Sin AGUILA_DEMO_LOGIN el servidor responde 404 y el login queda como siempre.
    fetch("/api/v1/auth/demo", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((options: DemoOptions | null) => setDemo(options?.enabled ? options : null))
      .catch(() => setDemo(null));
  }, []);

  async function demoEnter(path: string, body?: object) {
    try {
      const result = await fetch(path, {
        method: "POST", headers: {"Content-Type":"application/json"},
        body: JSON.stringify(body ?? {}),
      });
      if (result.ok) await identify();
      else setMessage(result.status === 503 ? "Autenticación sin configurar o no disponible." : "No se pudo entrar a la demo.");
    } catch { setMessage("Revisa tu conexión."); }
  }

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const credentials = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const result = await fetch("/api/v1/auth/login", {
        method: "POST", headers: {"Content-Type":"application/json"},
        body: JSON.stringify(credentials),
      });
      if (result.ok) await identify();
      else setMessage(result.status === 503 ? "Autenticación sin configurar o no disponible." : "No se pudo iniciar sesión.");
    } catch { setMessage("Revisa tu conexión."); }
  }

  async function logout() {
    try {
      const result = await fetch("/api/v1/auth/logout", {method:"POST"});
      if (!result.ok) throw new Error();
      forgetIdentity();
      if (user?.demo) await dropGuestStores();
      window.location.reload();
    } catch { window.alert("Conéctate para cerrar la sesión."); }
  }

  if (user) {
    const app = <App identity={user} onLogout={logout} onGoLanding={onGoLanding} />;
    return user.demo ? <><DemoBanner />{app}</> : app;
  }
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
        {demo && <DemoBanner />}
        {demo && (
          <section className="card" aria-labelledby="demo-access-title">
            <h2 id="demo-access-title">Entrar a la demo</h2>
            <p className="muted-text" style={{ marginTop: 0 }}>
              Obra de prueba {demo.site_id}. No usa cuentas reales.
            </p>
            {demo.accounts.map((item) => (
              <button key={item.account} type="button" className="btn btn-primary btn-block"
                style={{ minHeight: 54, marginBottom: 8 }}
                onClick={() => void demoEnter("/api/v1/auth/demo-login", { account: item.account })}>
                {item.label} · {item.email}
              </button>
            ))}
            {demo.guest && (
              <button type="button" className="btn btn-block" style={{ minHeight: 54 }}
                onClick={() => void demoEnter("/api/v1/auth/guest")}>
                Entrar sin cuenta (inspector invitado)
              </button>
            )}
            <p className="muted-text" style={{ marginBottom: 0 }}>
              Como invitado, la sesión se borra al cerrar el navegador.
            </p>
          </section>
        )}
        <section className="card">
          <h2>Iniciar sesión</h2>
          <p role="status" className="muted-text" style={{ marginTop: 0 }}>{message}</p>
          <form onSubmit={login}>
            <div className="field">
              <label htmlFor="auth-email">Correo</label>
              <input id="auth-email" type="email" name="email" autoComplete="username" required
                key={demo?.accounts[0]?.email ?? ""} defaultValue={demo?.accounts[0]?.email ?? ""} />
            </div>
            <div className="field">
              <label htmlFor="auth-password">Contraseña</label>
              <input id="auth-password" type="password" name="password" autoComplete="current-password" required />
            </div>
            <button type="submit" className="btn btn-primary btn-block" style={{ minHeight: 54 }}>
              Entrar
            </button>
          </form>
        </section>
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
