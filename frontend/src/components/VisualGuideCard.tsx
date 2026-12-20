import { useId, useRef, useState } from "react";
import { Search, ShieldAlert, X } from "lucide-react";
import type { VisualGuide } from "../constants/visualGuides";
import "./visualGuide.css";

function SafetyNote({ text }: { text: string }) {
  return <div className="visual-guide-safety">
    <ShieldAlert size={20} aria-hidden="true" />
    <p>{text}</p>
  </div>;
}

/** Static visual reference. The dialog has no access to capture or evaluation handlers. */
export function VisualGuideCard({
  guide,
  highlighted = false,
}: {
  guide: VisualGuide;
  highlighted?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  const [open, setOpen] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);

  function openGuide() {
    const element = dialog.current;
    if (!element || element.open) return;
    element.showModal();
    setOpen(true);
    element.scrollTop = 0;
    heading.current?.focus({preventScroll: true});
  }

  function closeGuide() {
    dialog.current?.close();
  }

  return (
    <aside
      className={`visual-guide${highlighted ? " visual-guide-highlighted" : ""}`}
      aria-label="Referencia visual del control"
    >
      <button
        ref={trigger}
        type="button"
        className={`visual-guide-trigger${imageFailed ? " visual-guide-no-image" : ""}`}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={openGuide}
      >
        {!imageFailed && <img className="visual-guide-thumbnail" src={guide.image} alt={guide.alt}
          loading="eager" decoding="async" onError={() => setImageFailed(true)} />}
        <span className="visual-guide-copy">
          <span className="visual-guide-eyebrow">
            {highlighted ? "Guía obligatoria para corregir foto" : "Referencia correcta"}
          </span>
          <strong className="visual-guide-title">{guide.title}</strong>
          <span className="visual-guide-focus">{guide.focus}</span>
          {guide.safetyNote && <span className="visual-guide-compact-safety">Solo revisión visual</span>}
          {imageFailed && <span className="visual-guide-missing">Imagen no disponible</span>}
        </span>
        <span className="visual-guide-badge"><Search size={16} aria-hidden="true" /> Ver guía</span>
      </button>

      <div className="visual-guide-desktop-details">
        <p className="visual-guide-checklist"><strong>Qué revisar</strong><br />{guide.checklistHint}</p>
        {guide.safetyNote && <SafetyNote text={guide.safetyNote} />}
        <p className="visual-guide-caption">Ejemplo orientativo. La conformidad requiere tu revisión.</p>
      </div>

      <dialog
        ref={dialog}
        className="visual-guide-dialog"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        onClose={() => { setOpen(false); trigger.current?.focus(); }}
        onClick={event => { if (event.target === event.currentTarget) closeGuide(); }}
      >
        <div className="visual-guide-dialog-content">
          <header>
            <span className="visual-guide-eyebrow">Referencia correcta</span>
            <h2 ref={heading} tabIndex={-1} id={titleId}>{guide.title}</h2>
            <p className="visual-guide-caption">Ejemplo de encuadre. La conformidad requiere tu revisión.</p>
          </header>
          {guide.safetyNote && <SafetyNote text={guide.safetyNote} />}
          {open && !imageFailed && <img className="visual-guide-large-image" src={guide.image} alt={guide.alt}
            loading="eager" decoding="async" onError={() => setImageFailed(true)} />}
          {imageFailed && <p className="visual-guide-caption" role="status">Imagen no disponible. Utiliza las indicaciones de texto.</p>}
          <section className="visual-guide-dialog-instructions" id={descriptionId}>
            <h3>Qué encuadrar</h3>
            <p>{guide.focus}</p>
            <h3>Qué revisar</h3>
            <p>{guide.checklistHint}</p>
          </section>
          <footer className="visual-guide-dialog-footer">
            <button type="button" className="btn btn-primary btn-block" onClick={closeGuide}>
              <X size={20} aria-hidden="true" /> Cerrar guía
            </button>
          </footer>
        </div>
      </dialog>
    </aside>
  );
}
