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
            <a href="#flujo">01/FLUJO</a>
            <a href="#problema">02/DATOS</a>
            <a href="#terreno">03/TERRENO</a>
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
                Inspección de obra con{" "}
                <span className="landing-title-accent">visión de altura</span>,
                incluso sin señal.
              </h1>
              <p className="landing-lead">
                Copiloto integral de terreno que convierte planos PDF en
                recorridos guiados, respalda cada observación con evidencia
                objetiva y exige validación humana del Encargado de Obra.
                Primera versión enfocada en obra fina y terminaciones.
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
                  Ver flujo en 3 pasos
                </a>
              </div>
              <div className="landing-spec-strip" aria-label="Capacidades técnicas clave">
                <span>114 CRITERIOS LOCALES</span>
                <span>HASTA 4 FOTOS · 640PX NITIDEZ</span>
                <span>GOLPE 5 S · CIERRE HUMANO</span>
              </div>
            </div>
          </div>
        </section>

        <section id="flujo" className="landing-band band-caliza">
          <div className="landing-container">
            <div className="landing-band-header">
              <div>
                <p className="landing-kicker">01 / Flujo de inspección</p>
                <h2 className="landing-h2">
                  Tres etapas con trazabilidad completa
                </h2>
              </div>
              <span className="landing-scope-tag">
                MVP: obra fina y terminaciones
              </span>
            </div>

            <div className="landing-grid-3">
              <article className="step-card">
                <div className="step-card-top">
                  <span className="step-index">01 · INPUT</span>
                  <FileText size={18} aria-hidden="true" className="step-icon" />
                </div>
                <h3>Plano PDF</h3>
                <p>
                  Identifica recintos desde tu plano y arma la pauta de
                  controles antes de bajar a subterráneos o pisos sin señal.
                </p>
              </article>

              <article className="step-card">
                <div className="step-card-top">
                  <span className="step-index">02 · EDGE</span>
                  <AudioWaveform size={18} aria-hidden="true" className="step-icon" />
                </div>
                <h3>Terreno sin red</h3>
                <p>
                  Voz guiada con el copiloto, prueba acústica FFT de 5 s y
                  hasta 4 fotos validadas a 640px guardadas directo en el
                  teléfono.
                </p>
              </article>

              <article className="step-card step-card-manager">
                <div className="step-card-top">
                  <span className="step-index manager">03 · REVIEW</span>
                  <ClipboardCheck size={18} aria-hidden="true" className="step-icon manager" />
                </div>
                <h3>Bandeja del Encargado</h3>
                <p>
                  Comparación Antes vs. Después, referencia normativa y firma
                  humana obligatoria para aprobar o reabrir cada cierre.
                </p>
              </article>
            </div>
          </div>
        </section>

        <section id="problema" className="landing-band band-dark">
          <div className="landing-container">
            <div className="landing-section-head">
              <p className="landing-kicker dark">02 / Evidencia del problema en Chile</p>
              <h2 className="landing-h2 dark">
                Las fallas que no se detectan a tiempo cuestan caro en plazo,
                retrabajos y postventa
              </h2>
              <p className="landing-section-desc dark">
                En la etapa de terminaciones y preentrega, depender de planillas
                aisladas y fotos sueltas dificulta saber qué controles faltan
                por cerrar y qué se corrigió antes de entregar, exponiendo a la
                constructora a atrasos, retrabajos y postventa bajo el Art. 18
                LGUC.
              </p>
            </div>

            <div className="telemetry-stats" role="list">
              <article className="telemetry-cell" role="listitem">
                <div className="telemetry-value">494</div>
                <div className="telemetry-label">
                  Empresas medianas en edificación residencial (24,8 M UF)
                </div>
                <div className="telemetry-source">
                  SII actividad 410010 · 2025
                </div>
              </article>
              <article className="telemetry-cell" role="listitem">
                <div className="telemetry-value">82%</div>
                <div className="telemetry-label">
                  Requerimientos de postventa en departamentos el primer año
                </div>
                <div className="telemetry-source">
                  PlanOK Q1 2026 · Art. 18 LGUC
                </div>
              </article>
              <article className="telemetry-cell" role="listitem">
                <div className="telemetry-value">28 a 33 d</div>
                <div className="telemetry-label">
                  Promedio de inspección en postventa frente a 11 d de reparación
                </div>
                <div className="telemetry-source">
                  PlanOK Q1 2026
                </div>
              </article>
            </div>
          </div>
        </section>

        <section className="landing-band band-caliza">
          <div className="landing-container">
            <div className="landing-section-head">
              <p className="landing-kicker">03 / Roles y trazabilidad</p>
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

        <section id="terreno" className="landing-band band-dark">
          <div className="landing-container">
            <div className="landing-section-head">
              <p className="landing-kicker dark">04 / Realidad de faena</p>
              <h2 className="landing-h2 dark">
                Sin renovar celulares, sin depender de internet y con privacidad
                total
              </h2>
            </div>

            <div className="landing-grid-2">
              <article className="dark-panel">
                <h3>
                  <WifiOff size={18} aria-hidden="true" />
                  Funciona en los celulares que tu obra ya usa
                </h3>
                <ul>
                  <li>
                    Opera fluido en teléfonos estándar de terreno, sin exigir
                    equipos de gama alta.
                  </li>
                  <li>
                    Recorre subterráneos y pisos sin señal con planos, voz
                    guiada y fotos validadas a 640px.
                  </li>
                  <li>
                    Respalda y sincroniza automáticamente al volver la
                    cobertura, sin perder registros.
                  </li>
                </ul>
              </article>
              <article className="dark-panel accent">
                <h3>
                  <ShieldCheck size={18} aria-hidden="true" />
                  Control y resguardo para tu constructora
                </h3>
                <ul>
                  <li>
                    Tus planos, contratos y especificaciones permanecen bajo
                    control de la obra.
                  </li>
                  <li>
                    Operación escalable y predecible, sin cobros sorpresa por
                    consulta en terreno.
                  </li>
                  <li>
                    Cero cierres automáticos: la IA asiste, pero el Encargado
                    de Obra valida y decide.
                  </li>
                </ul>
              </article>
            </div>
          </div>
        </section>

        <section className="landing-cta-strip">
          <div className="landing-container landing-cta-inner">
            <div>
              <h2>Pruébalo ahora desde tu celular</h2>
              <p>
                Recorre el flujo completo de Inspector en terreno (incluyendo
                importación de plano PDF y modo sin señal) y valida el cierre
                en la Bandeja del Encargado.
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
            Inspección integral con validación humana
          </span>
        </div>
      </footer>
    </div>
  );
}
