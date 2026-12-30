/**
 * Areyto › home (guide 2.2.0, Hector 30-dec-2026): the domain of the slice, with no page in it.
 *
 * Areyto opens on a hero card (the Marketplace's own) and, under it, three sections in this order: «Primeros pasos»
 * (the first journey's steps, each with where it stands), «Conceptos clave» (what ECH0 is made of, in plain words) and
 * «Plugins» (every installed plugin's guide). Each row is a name and ›; tapping a step opens the journey on it,
 * tapping a concept opens its page, tapping a plugin opens its guide.
 */

/** The three sections, in Hector's order; each is its words' key `home.<id>`. */
export const SECTIONS = ["getting_started", "concepts", "plugins"];

/** The key concepts, in their order; each one's words are `concept.<id>.title`, `.line` and `.text`. */
export const CONCEPTS = ["core", "plugins", "ai", "memory", "artifacts", "store", "orbit"];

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

/** Whether the journey reached its end («Volver a empezar»), else «Seguir» (skipped steps after «Saltar todo» are not
 *  done: «Seguir» begins it again). */
export const journeyFinished = (j) => !!j && (j.status === "done" || (j.status === "hidden" && j.step === null));

/** The count of the steps really done. */
export const stepsDone = (j) => ((j && j.steps) || []).filter((x) => x.state === "done").length;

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
