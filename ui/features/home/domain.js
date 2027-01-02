/**
 * Areyto › home (guide 2.2.0, Hector 30-dec-2026): the domain of the slice, with no page in it.
 *
 * Areyto opens on a hero card (the Marketplace's own) and, under it, three sections in this order: «Primeros pasos»,
 * «Conceptos clave» (what ECH0 is made of, in plain words) and «Plugins» (every installed plugin's guide). Each row is
 * a name and ›; tapping a concept opens its page, tapping a plugin opens its guide.
 *
 * «Primeros pasos» (guide 2.4.0, Hector 2-jan-2027): three rows, «Conecta tu IA» (the journey opened on that step),
 * «Dar permisos» (Ajustes › Sistema › Permisos, Done once the system gave ECH0 what it needs) and «Primeros objetivos»,
 * its own page with the journey's goals (make, share, more), each opening the journey on it.
 */

/** The three sections, in Hector's order; each is its words' key `home.<id>`. */
export const SECTIONS = ["getting_started", "concepts", "plugins"];

/** The key concepts, in their order; each one's words are `concept.<id>.title`, `.line` and `.text`. */
export const CONCEPTS = ["core", "plugins", "store", "orbit"];

/** The journey's step «Primeros pasos» shows as its own row. */
export const AI_STEP = "ai";

/** The journey's steps «Primeros objetivos» lists, in the journey's order. */
export const GOALS = ["make", "share", "more"];

/** Where the system's permissions to ECH0 are given (nix.permissions' screen, Ajustes › Sistema › Permisos). */
export const PERMISSIONS_SCREEN = "/v1/accesos";

const HOUSE = "nix";

/** The journey's steps as rows: each id with its state ("todo", "done", "skipped", "later") and whether it is the
 *  step the journey is on, in the journey's own order (`steps`, its STEPS). */
export function stepRows(journey, steps) {
  const found = (journey && journey.steps) || [];
  return steps.map((id) => {
    const s = found.find((x) => x.id === id) || {};
    return { id, state: s.state || "todo", current: !!journey && journey.step === id };
  });
}

/** The words' key of the line under a step's name: done, skipped, for later, next; none for a step still ahead. */
export function stepNote(row) {
  if (row.state === "done") return "finished";
  if (row.state === "skipped") return "home.skipped";
  if (row.state === "later") return "home.later";
  return row.current ? "home.next" : "";
}

/** Whether every goal is done (the «Primeros objetivos» row then shows Done). */
export const goalsDone = (journey) => stepRows(journey, GOALS).every((s) => s.state === "done");

/** Whether the system gave ECH0 what it needs, from nix.permissions permissions.get ({permisos, mac, regrant}): true
 *  when screen recording and accessibility are given and nothing is left to give again, false when one is not, null
 *  when it cannot be said (no answer, or a computer that asks ECH0 for no permissions). */
export function permissionsGiven(answer) {
  if (!answer || answer.mac !== true || !answer.permisos || typeof answer.permisos !== "object") return null;
  const { accessibility, screen_recording: screen } = answer.permisos;
  if (typeof accessibility !== "boolean" || typeof screen !== "boolean") return null;
  const regrant = Array.isArray(answer.regrant) ? answer.regrant : [];
  return accessibility && screen && regrant.length === 0;
}

/** The installed plugins' guides in one list: NIX's first, then other creators', then the ones made here. */
export function pluginGuides(guides) {
  const list = guides || [];
  return [
    ...list.filter((g) => g.author === HOUSE),
    ...list.filter((g) => g.author !== HOUSE && g.source === "store"),
    ...list.filter((g) => g.author !== HOUSE && g.source !== "store"),
  ];
}

// The screen's views (the fragment of /v1/guias) this slice owns or links to.
const CONCEPT_VIEW = /^concepto\/([a-z]+)$/;
const STEP_VIEW = /^recorrido\/([a-z]+)$/;

/** «Primeros objetivos»' page. */
export const GOALS_VIEW = "objetivos";

/** A concept's view, «concepto/<id>». */
export const conceptView = (id) => `concepto/${id}`;
/** The concept's id when the view is a known concept's page, else "". */
export function conceptOf(view) {
  const m = CONCEPT_VIEW.exec(String(view || ""));
  return m && CONCEPTS.includes(m[1]) ? m[1] : "";
}

/** The journey opened on one step, «recorrido/<id>». */
export const stepView = (id) => `recorrido/${id}`;
/** The step's id when the view is the journey opened on one of `steps`, else "". */
export function stepOf(view, steps) {
  const m = STEP_VIEW.exec(String(view || ""));
  return m && steps.includes(m[1]) ? m[1] : "";
}
