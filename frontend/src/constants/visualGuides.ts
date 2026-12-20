import type { ControlInstance } from "../types";

export type VisualGuideId = "ceramica" | "silicona" | "pendiente" | "aplomo" | "pintura" | "sanitario" | "electrico";

export interface VisualGuide {
  id: VisualGuideId;
  image: `/guides/${VisualGuideId}.jpeg`;
  title: string;
  alt: string;
  focus: string;
  checklistHint: string;
  safetyNote?: string;
}

export const visualGuides: Readonly<Record<VisualGuideId, VisualGuide>> = {
  ceramica: {
    id: "ceramica",
    image: "/guides/ceramica.jpeg",
    title: "Revestimientos y cerámicas",
    alt: "Ejemplo de un paño cerámico con juntas y encuentros visibles",
    focus: "Paño de frente: esquinas y juntas.",
    checklistHint: "Revisa cruces de juntas, encuentros con vanos, cejas y piezas sueltas. Para el ensayo acústico, utiliza una baldosa de referencia verificada y sigue los pasos del control activo.",
  },
  silicona: {
    id: "silicona",
    image: "/guides/silicona.jpeg",
    title: "Sellos de silicona",
    alt: "Ejemplo de cordón de silicona visible en un encuentro de zona húmeda",
    focus: "Cordón completo y esquinas.",
    checklistHint: "Incluye la unión entre el artefacto y el muro. Busca discontinuidades, cortes, burbujas o desprendimientos visibles.",
  },
  pendiente: {
    id: "pendiente",
    image: "/guides/pendiente.jpeg",
    title: "Pendiente hacia desagüe",
    alt: "Ejemplo de piso de zona húmeda y rejilla de evacuación",
    focus: "Rejilla y piso circundante.",
    checklistHint: "Incluye el recorrido visible del agua hacia la rejilla. Busca empozamientos y contrapendientes. La pendiente de referencia del 1–2 % solo aplica cuando está especificada en el proyecto y requiere comprobación humana; una foto no mide el porcentaje.",
  },
  aplomo: {
    id: "aplomo",
    image: "/guides/aplomo.jpeg",
    title: "Aplomo y ajuste de marcos",
    alt: "Ejemplo de revisión del alineamiento de una terminación o marco",
    focus: "Marco completo y encuentro con el muro.",
    checklistHint: "Observa la alineación, las holguras y los encuentros. Una imagen es respaldo visual; la tolerancia requiere la comprobación indicada por el control.",
  },
  pintura: {
    id: "pintura",
    image: "/guides/pintura.jpeg",
    title: "Pintura y terminaciones",
    alt: "Ejemplo de revisión de una superficie de terminación con luz lateral",
    focus: "Paño y marco con luz lateral.",
    checklistHint: "Incluye el paño completo y un detalle. Busca manchas, rayas, marcas y zonas sin terminar. La luz rasante cercana (aprox. 20 cm) ayuda a mostrar irregularidades visibles.",
  },
  sanitario: {
    id: "sanitario",
    image: "/guides/sanitario.jpeg",
    title: "Terminaciones sanitarias",
    alt: "Vista exterior de un sifón, sus uniones y flexibles bajo un lavamanos",
    focus: "Sifón y uniones visibles.",
    checklistHint: "Observa restos de humedad, goteos visibles o uniones deterioradas sin intervenir la instalación.",
    safetyNote: "RIDAA-R03 · Solo inspección visual pasiva. No presurizar ni intervenir instalaciones; la prueba corresponde a personal autorizado.",
  },
  electrico: {
    id: "electrico",
    image: "/guides/electrico.jpeg",
    title: "Terminaciones eléctricas",
    alt: "Vista exterior de un interruptor y un enchufe tipo L con placa instalada",
    focus: "Placa y rótulos desde el exterior.",
    checklistHint: "Observa placas completas, alineación, rotulación y daños visibles desde una posición segura.",
    safetyNote: "RIC-E04/E07 · Solo inspección externa. No abrir tableros ni cajas energizadas, ni manipular conductores. Solicita revisión por personal autorizado.",
  },
};

const currentSteps = {
  CERAMICA_ADHERENCIA: "ceramica",
  CERAMICA_MURO_COCINA: "ceramica",
  SELLO_SILICONA_TINA: "silicona",
  PENDIENTE_DESAGUE: "pendiente",
  CUBIERTA_Y_SELLO_LAVAPLATOS: "silicona",
  DIFERENCIAL_Y_ROTULACION: "electrico",
  PUERTAS_VENTANAS_Y_PINTURA: "pintura",
} satisfies Record<string, VisualGuideId>;

type VisualGuideItem = Pick<ControlInstance, "step_code"> & Partial<Pick<ControlInstance, "specialty">>;

/** Presentation only. The control's code is stable across offline snapshots. */
export function getVisualGuideForItem(item: VisualGuideItem | null | undefined): VisualGuide | null {
  if (!item) return null;
  const code = item.step_code?.trim().toUpperCase().replace(/[-\s]+/g, "_") ?? "";
  if (code === "CUBIERTA_Y_SELLO_LAVAPLATOS") {
    return { ...visualGuides.silicona,
      focus: "Lavaplatos: perímetro y uniones.",
      checklistHint: "Incluye las uniones de la cubierta y observa cortes o discontinuidades. La imagen ilustra el encuadre de un sello continuo en una zona húmeda.",
    };
  }
  if (code === "DIFERENCIAL_Y_ROTULACION") {
    return { ...visualGuides.electrico,
      focus: "Exterior del tablero y rótulos.",
      checklistHint: "Observa los rótulos visibles y el estado exterior. La imagen ilustra terminaciones de artefactos, no una prueba del tablero.",
    };
  }
  if (Object.hasOwn(currentSteps, code)) return visualGuides[currentSteps[code as keyof typeof currentSteps]];

  // Explicit families for future dedicated controls, not inferred from arbitrary titles/notes.
  if (/^(?:ELECTRICIDAD|ELECTRICO|TABLERO|ENCHUFE|INTERRUPTOR|RIC_E0[47])(?:_|$)/.test(code) || item.specialty === "ELECTRICIDAD") return visualGuides.electrico;
  if (/^(?:SANITARIO|SIFON|RIDAA_R03)(?:_|$)/.test(code)) return visualGuides.sanitario;
  if (/^(?:CERAMICA|REVESTIMIENTO_CERAMICO)(?:_|$)/.test(code)) return visualGuides.ceramica;
  if (/^(?:SILICONA|SELLO_SILICONA)(?:_|$)/.test(code)) return visualGuides.silicona;
  if (/^(?:PENDIENTE|ESCURRIMIENTO)(?:_|$)/.test(code)) return visualGuides.pendiente;
  if (/^(?:APLOMO|AJUSTE_MARCO)(?:_|$)/.test(code)) return visualGuides.aplomo;
  if (/^(?:PINTURA|YESO)(?:_|$)/.test(code)) return visualGuides.pintura;
  return null;
}
