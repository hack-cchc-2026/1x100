import type { ControlInstance } from "../types";

// La cobertura incluye pendientes. El recorrido automático solo ofrece pasos sin visitar.
export function nextUnvisited(controls: ControlInstance[], skip?: string) {
  return controls.find(c => c.is_applicable && c.control_state === "PENDING" && c.instance_id !== skip) ?? null;
}

export function visitControl(controls: ControlInstance[], selected: string | null) {
  return (selected && controls.find(c => c.instance_id === selected)) || nextUnvisited(controls);
}
