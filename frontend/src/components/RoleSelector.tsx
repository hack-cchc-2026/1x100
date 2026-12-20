import {
  ClipboardCheck,
  HardHat,
  RefreshCw,
} from "lucide-react";
import { buildHeaderMeta } from "../lib/accessUi";

export type AppRole = "inspector" | "manager";

interface RoleGateProps {
  online: boolean;
  pendingInboxCount: number;
  pendingOpsCount: number;
  onSelectRole: (role: AppRole) => void;
  onGoLanding?: () => void;
}

/**
 * Pantalla inicial de selección explícita de rol para separar responsabilidades
 * entre Inspector en terreno y Encargado de Obra.
 */
export function RoleGate({
  online,
  pendingInboxCount,
  pendingOpsCount,
  onSelectRole,
  onGoLanding,
}: RoleGateProps) {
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
            <p className="role-gate-subtitle">
              Inspección de obra en terreno
            </p>
          </div>
        </div>

        <h2 className="role-gate-prompt">Elige cómo vas a trabajar ahora</h2>

        <div className="role-card-list">
          <button
            type="button"
            className="role-card inspector"
            onClick={() => onSelectRole("inspector")}
          >
            <div className="role-card-icon" aria-hidden="true">
              <HardHat size={26} />
            </div>
            <div className="role-card-body">
              <div className="role-card-head">
                <span className="role-card-name">Inspector en terreno</span>
                {pendingOpsCount > 0 && (
                  <span className="badge info">{pendingOpsCount} por enviar</span>
                )}
              </div>
              <p className="role-card-desc">
                Recorre recintos paso a paso, captura fotos y audio de golpe, y
                envía informes al encargado.
              </p>
            </div>
          </button>

          <button
            type="button"
            className="role-card manager"
            onClick={() => onSelectRole("manager")}
          >
            <div className="role-card-icon" aria-hidden="true">
              <ClipboardCheck size={26} />
            </div>
            <div className="role-card-body">
              <div className="role-card-head">
                <span className="role-card-name">Encargado de Obra</span>
                {pendingInboxCount > 0 && (
                  <span className="badge warn">
                    {pendingInboxCount} pendiente{pendingInboxCount === 1 ? "" : "s"}
                  </span>
                )}
              </div>
              <p className="role-card-desc">
                Recibe informes, compara fotos antes y después, valida o reabre
                cierres y consulta desempeño.
              </p>
            </div>
          </button>
        </div>

        <div className="role-gate-footer">
          <span className={`status-indicator ${online ? "online" : "offline"}`}>
            <span className="status-dot" aria-hidden="true" />
            {online ? "EN LÍNEA" : "OFFLINE (MODO TERRENO)"}
          </span>
          <p className="role-gate-note">
            Águila · Visión de altura para la obra
          </p>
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

interface AppHeaderProps {
  role: AppRole;
  online: boolean;
  pendingOpsCount: number;
  demoMode?: boolean;
  canSwitchRole?: boolean;
  development?: boolean;
  onChangeRole: () => void;
  onLogout?: () => void;
  onSyncQueue: () => void;
}

/**
 * Cabecera compacta y fija con rol activo, indicador de modo, salida y estado de red.
 */
export function AppHeader({
  role,
  online,
  pendingOpsCount,
  demoMode = false,
  canSwitchRole = false,
  development = false,
  onChangeRole,
  onLogout,
  onSyncQueue,
}: AppHeaderProps) {
  const isInspector = role === "inspector";
  const headerMeta = buildHeaderMeta({ demoMode, canSwitchRole, development });

  return (
    <header className="app-header">
      <div className="app-header-inner">
        <div className="header-left">
          <img
            src="/icon-aguila.svg"
            alt="Águila"
            width={24}
            height={24}
            className="header-brand-icon"
          />
          <span className="header-role-tag">
            {isInspector ? "INSPECTOR" : "ENCARGADO"}
          </span>
          {headerMeta.modeBadge && (
            <span
              className={
                headerMeta.modeBadge === "Modo Demo"
                  ? "header-demo-badge"
                  : "header-admin-badge"
              }
            >
              {headerMeta.modeBadge}
            </span>
          )}
        </div>

        <div className="header-right">
          {pendingOpsCount > 0 && isInspector && (
            <button
              type="button"
              className="queue-pill-btn"
              onClick={onSyncQueue}
              disabled={!online}
              aria-label={`Cola pendiente: ${pendingOpsCount} operaciones`}
            >
              <RefreshCw size={12} aria-hidden="true" />
              COLA {pendingOpsCount}
            </button>
          )}
          <span
            className={`status-indicator ${online ? "online" : "offline"}`}
            aria-live="polite"
          >
            <span className="status-dot" aria-hidden="true" />
            {online ? "EN LÍNEA" : "OFFLINE"}
          </span>
          {headerMeta.showRoleSwitch && !development && (
            <button
              type="button"
              className="btn-switch-role"
              onClick={onChangeRole}
              aria-label="Cambiar entre Inspector y Encargado"
            >
              Cambiar rol
            </button>
          )}
          <button
            type="button"
            className="btn-switch-role"
            onClick={development ? onChangeRole : (onLogout ?? onChangeRole)}
            aria-label={headerMeta.exitLabel}
          >
            {headerMeta.exitLabel}
          </button>
        </div>
      </div>
    </header>
  );
}
