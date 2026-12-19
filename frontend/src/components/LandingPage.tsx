import {
  ArrowRight,
  AudioWaveform,
  ClipboardCheck,
  FileText,
  HardHat,
  ShieldCheck,
  WifiOff,
} from "lucide-react";
import "./landing.css";

interface LandingPageProps {
  onStartDemo: () => void;
}

/**
 * Portada comercial de Aguila (Opcion B: Basalto y Caliza Alternado)
 * con acceso directo a la aplicacion de terreno /app.
 */
export function LandingPage({ onStartDemo }: LandingPageProps) {
  return (
    <div className="landing">
      <header className="landing-nav">
        <div className="landing-container landing-nav-inner">
          <a href="#inicio" className="landing-brand">
            <img src="/icon-aguila.svg" alt="" width={30} height={30} />
            <span>
              Águila<span className="landing-brand-dot">.</span>
            </span>
          </a>

          <nav className="landing-nav-links" aria-label="Secciones de la portada">
            <a href="#problema">01/PROBLEMA</a>
            <a href="#flujo">02/SOLUCIÓN</a>
            <a href="#capacidades">03/CAPACIDADES</a>
          </nav>

          <div className="landing-nav-right">
            <span className="landing-nav-status" aria-label="Disponible sin conexión">
              <span className="landing-status-dot" aria-hidden="true" />
              OFFLINE READY
            </span>
            <button
              type="button"
              className="landing-nav-cta"
              onClick={onStartDemo}
            >
              Iniciar Demo
            </button>
          </div>
        </div>
      </header>

      <main id="inicio">
        <section className="landing-hero">
          <div className="landing-hero-grid-overlay" aria-hidden="true" />
          <div className="landing-container landing-hero-inner">
            <div className="landing-hero-copy">
              <h1 className="landing-title">
                De un hallazgo detectado a una{" "}
                <span className="landing-title-accent">corrección verificada</span>,
                antes de entregar.
              </h1>
              <p className="landing-lead">
                Copiloto para terminaciones y preentrega de departamentos. El
                inspector registra el hallazgo desde el celular, aun sin señal;
                un agente lo cruza con la normativa, propone cómo repararlo y
                arma el plan, y el Encargado de Obra decide y valida el cierre.
              </p>
              <div className="landing-actions">
                <button
                  type="button"
                  className="landing-btn-primary"
                  onClick={onStartDemo}
                >
                  Abrir /app ahora
                  <ArrowRight size={17} aria-hidden="true" />
                </button>
                <a href="#flujo" className="landing-btn-secondary">
                  Ver cómo funciona
                </a>
              </div>
              <div className="landing-spec-strip" aria-label="Capacidades técnicas clave">
                <span>87 REGLAS LOCALES</span>
                <span>AGENTE DE SOLUCIONES</span>
                <span>CIERRE HUMANO OBLIGATORIO</span>
              </div>
            </div>
          </div>
        </section>

        <section id="problema" className="landing-band band-dark">
          <div className="landing-container">
            <div className="landing-section-head">
              <p className="landing-kicker dark">01 / El problema</p>
              <h2 className="landing-h2 dark">
                El defecto se ve. Lo difícil es que llegue al responsable y se
                cierre antes de entregar.
              </h2>
              <p className="landing-section-desc dark">
                En las constructoras medianas de edificación residencial en
                altura, los hallazgos de terminaciones viven en fotos de
                WhatsApp y planillas. El jefe de obra pierde de vista qué
                defectos siguen pendientes, quién debe corregirlos y si se
                resolvieron antes de liberar cada departamento.
              </p>
            </div>

            <div className="telemetry-stats" role="list">
              <article className="telemetry-cell" role="listitem">
                <div className="telemetry-value">494</div>
                <div className="telemetry-label">
                  Constructoras medianas de edificios residenciales, con 24,8
                  millones de UF en ventas en 2025
                </div>
                <div className="telemetry-source">
                  SII · Estadísticas de empresas 2025
                </div>
              </article>
              <article className="telemetry-cell" role="listitem">
                <div className="telemetry-value">82%</div>
                <div className="telemetry-label">
                  De los requerimientos de postventa de departamentos llega en
                  el primer año
                </div>
                <div className="telemetry-source">
                  PlanOK · Reporte de postventa Q1 2026
                </div>
              </article>
              <article className="telemetry-cell" role="listitem">
                <div className="telemetry-value">28–33 vs. 11</div>
                <div className="telemetry-label">
                  Días de inspección frente a días de reparación en postventa
                </div>
                <div className="telemetry-source">
                  PlanOK · Reporte de postventa Q1 2026
                </div>
              </article>
            </div>
          </div>
        </section>

        <section id="flujo" className="landing-band band-caliza">
          <div className="landing-container">
            <div className="landing-band-header">
              <div>
                <p className="landing-kicker">02 / La solución</p>
                <h2 className="landing-h2">
                  Detectar, resolver y verificar, con una persona decidiendo
                </h2>
              </div>
              <span className="landing-scope-tag">
                Demo: un baño del DEPTO-302 · datos ficticios
              </span>
            </div>

            <div className="landing-grid-3">
              <article className="step-card">
                <div className="step-card-top">
                  <span className="step-index">01 · DETECTAR</span>
                  <FileText size={18} aria-hidden="true" className="step-icon" />
                </div>
                <h3>Hallazgo y cruce normativo</h3>
                <p>
                  El inspector sigue la pauta del recinto, registra el defecto
                  con hasta 4 fotos y un golpe acústico de 5 segundos, y Águila lo contrasta con reglas
                  OGUC, CDT, RIC y RIDAA, incluido baño accesible.
                </p>
              </article>

              <article className="step-card">
                <div className="step-card-top">
                  <span className="step-index">02 · RESOLVER</span>
                  <AudioWaveform size={18} aria-hidden="true" className="step-icon" />
                </div>
                <h3>Soluciones, plan y responsable</h3>
                <p>
                  El agente propone 2 o 3 reparaciones. El encargado elige una y
                  el agente arma recursos, presupuesto y plazos contra el Gantt,
                  con el subcontratista responsable y su plazo contractual.
                </p>
              </article>

              <article className="step-card step-card-manager">
                <div className="step-card-top">
                  <span className="step-index manager">03 · VERIFICAR</span>
                  <ClipboardCheck size={18} aria-hidden="true" className="step-icon manager" />
                </div>
                <h3>Cierre e índice de recontratación</h3>
                <p>
                  Foto antes y después, y el encargado aprueba o reabre. Cada
                  cierre alimenta el índice de recontratación del
                  subcontratista, con su nivel de certeza.
                </p>
              </article>
            </div>
          </div>
        </section>

        <section id="capacidades" className="landing-band band-dark">
          <div className="landing-container">
            <div className="landing-section-head">
              <p className="landing-kicker dark">03 / Capacidades</p>
              <h2 className="landing-h2 dark">
                Lo que hace hoy y lo que viene
              </h2>
            </div>

            <div className="landing-grid-2">
              <article className="dark-panel">
                <h3>
                  <WifiOff size={18} aria-hidden="true" />
                  Funciona hoy en la demo
                </h3>
                <ul>
                  <li>
                    Pauta guiada por recinto y alcance desde un plano PDF, con
                    captura sin señal que sincroniza al volver la red.
                  </li>
                  <li>
                    Hasta 4 fotos por control con control de calidad, golpe
                    acústico de 5 segundos como indicio y copiloto por voz con
                    Gemma y Whisper.
                  </li>
                  <li>
                    Cruce con 87 reglas normativas en borrador, agente de
                    soluciones con presupuesto y plazos de la obra Los Boldos.
                  </li>
                  <li>
                    Bandeja del encargado con antes y después, cierre humano e
                    índice de recontratación con retención sugerida.
                  </li>
                </ul>
              </article>
              <article className="dark-panel accent">
                <h3>
                  <ShieldCheck size={18} aria-hidden="true" />
                  En el roadmap
                </h3>
                <ul>
                  <li>
                    Visión: la consulta de foto con Gemma ya existe, apagada por
                    defecto; falta validarla con fotos reales.
                  </li>
                  <li>
                    Retención automática de Estados de Pago (hoy solo se
                    sugiere).
                  </li>
                  <li>Otros recintos y etapas: logia, fachadas, obra gruesa.</li>
                  <li>
                    Drones para avance de obra e inspección exterior, y normas
                    técnicas MINVU.
                  </li>
                </ul>
              </article>
            </div>
          </div>
        </section>

        <section className="landing-band band-caliza">
          <div className="landing-container">
            <div className="landing-section-head">
              <p className="landing-kicker">04 / Roles y trazabilidad</p>
              <h2 className="landing-h2">
                Dos roles separados, una misma evidencia inmutable
              </h2>
              <p className="landing-section-desc">
                Diseñado para luz de sol directa, guantes y señal intermitente.
                Cada control y fotografía queda fechado y respaldado sin
                sobrescribir el registro original.
              </p>
            </div>

            <div className="editorial-columns">
              <article className="editorial-col">
                <div className="editorial-col-head">
                  <HardHat size={18} aria-hidden="true" />
                  <span>Inspector en terreno</span>
                </div>
                <p>
                  Recorre cada recinto paso a paso con botones amplios al
                  alcance del pulgar, guía por voz, notas rápidas sin teclado y
                  sincronización sin duplicados al volver la señal.
                </p>
              </article>
              <article className="editorial-col">
                <div className="editorial-col-head">
                  <ClipboardCheck size={18} aria-hidden="true" />
                  <span>Encargado de Obra</span>
                </div>
                <p>
                  Recibe informes versionados (parciales o completos), revisa
                  evidencia Antes vs. Después lado a lado y aprueba o reabre
                  cada cierre con fundamento humano obligatorio.
                </p>
              </article>
              <article className="editorial-col">
                <div className="editorial-col-head">
                  <ShieldCheck size={18} aria-hidden="true" />
                  <span>Respaldo normativo</span>
                </div>
                <p>
                  Conecta cada observación con criterios chilenos de referencia
                  (CDT, OGUC, RIC y RIDAA). La asistencia apoya la revisión,
                  pero ningún hallazgo se cierra por sí solo.
                </p>
              </article>
            </div>
          </div>
        </section>

        <section className="landing-cta-strip">
          <div className="landing-container landing-cta-inner">
            <div>
              <h2>Pruébalo ahora desde tu celular</h2>
              <p>
                Registra un hallazgo en el baño como Inspector en terreno, pide
                soluciones al agente y valida el cierre como Encargado de Obra.
                Modo demo con datos ficticios.
              </p>
            </div>
            <button
              type="button"
              className="landing-btn-basalt"
              onClick={onStartDemo}
            >
              Iniciar Demo
              <ArrowRight size={17} aria-hidden="true" />
            </button>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <div className="landing-container landing-footer-inner">
          <span className="landing-footer-brand">
            <img
              src="/aguila-avatar.jpg"
              alt=""
              width={26}
              height={26}
              className="landing-footer-avatar"
            />
            <strong>Águila</strong> · Visión de altura para la obra
          </span>
          <span className="landing-footer-mono">
            Terminaciones y preentrega con validación humana
          </span>
        </div>
      </footer>
    </div>
  );
}
