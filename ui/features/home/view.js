/**
 * Areyto › home (guide 2.2.0): the page, in Graphite's components only (gr-row, gr-stack, gr-section-title, gr-icon,
 * gr-card) and the Marketplace's hero card (its gradient and its line, the class the screen styles).
 *
 * The page's tools come in as ports ({el, w, go, titleOf}): nothing here reaches ECH0 on its own.
 *   el(tag, attrs, ...kids)  Graphite's elements, texts by textContent
 *   w(key, values)           a word of ui/i18n.json in the owner's language
 *   go(to)                   the shell's navigation
 *   titleOf(guide)           a plugin's public name
 */
import { AI_STEP, CONCEPTS, GOALS, GOALS_VIEW, PERMISSIONS_SCREEN, conceptView, goalsDone, pluginGuides, stepNote, stepRows,
  stepView } from "./domain.js?v=2.4.1";

/** The class of the hero card; the screen adds its style once (the Marketplace's `.s-ech0-card`, the same rules). */
export const CARD = "g-areyto-card";

/** A row as ECH0's other screens have it: its name, a line under it when there is one, and ›. */
function row(ports, attrs, name, sub, to) {
  const { el, go } = ports;
  const r = el("gr-row", { interactive: true, wrap: true, flush: true, ...attrs }, name,
    sub ? el("span", { slot: "sub" }, sub) : null, el("span", { slot: "meta" }, "›"));
  r.addEventListener("click", () => go(to));
  return r;
}

/** The attributes that show a row as done (Graphite's good status and the word «Hecho»). */
const doneAttrs = (w, done) => (done ? { status: "good", "status-label": w("finished") } : {});

/** A journey step's row: its name, where it stands (not when done: the status says it) and ›, opening the journey on it. */
function stepRow(ports, s) {
  const { w } = ports;
  const note = stepNote(s);
  return row(ports, { "data-step": s.id, ...doneAttrs(w, s.state === "done") }, w(`step.${s.id}`),
    note && s.state !== "done" ? w(note) : "", "#" + stepView(s.id));
}

/** A section: its title, then its rows inside one card (the Marketplace's own, Hector 1-jan-2027). Its rows are
 *  `flush` there, as the Marketplace's: the card's padding is their inset, not twice. */
const section = (ports, key, ...rows) => ports.el("gr-stack", { gap: "8", "data-section": key },
  ports.el("gr-section-title", {}, ports.w(`home.${key}`)),
  ports.el("gr-card", {}, ports.el("gr-stack", { gap: "0" }, ...rows)));

/** The hero card: Areyto's mark and its line (no name: Hector, 1-jan-2027), over the theme's own gradient upside down. */
export function heroCard(ports) {
  const { el, w } = ports;
  return el("div", { class: CARD, "data-hero": "" },
    el("gr-icon", { name: "mark-guide", label: "" }),
    el("p", { role: "heading", "aria-level": "1" }, w("home.lead")));
}

/** «Primeros pasos» (guide 2.4.0): «Conecta tu IA», «Dar permisos» (Done when `permissions` is true; no state when it
 *  is null, unknown) and «Primeros objetivos» (Done when every goal is). */
export function gettingStarted(ports, journey, steps, permissions = null) {
  const { w } = ports;
  const [ai] = stepRows(journey, steps).filter((s) => s.id === AI_STEP);
  return section(ports, "getting_started",
    ai ? stepRow(ports, ai) : null,
    row(ports, { "data-row": "permissions", ...doneAttrs(w, permissions === true) }, w("home.permissions"), "", PERMISSIONS_SCREEN),
    row(ports, { "data-row": "goals", ...doneAttrs(w, !!journey && goalsDone(journey)) }, w("home.goals"), "", "#" + GOALS_VIEW));
}

/** «Primeros objetivos»' page drawn into `holder`: one card, a row per goal of the journey, each where it stands. */
export function drawGoals(ports, holder, { journey, steps }) {
  const { el } = ports;
  const rows = stepRows(journey, steps).filter((s) => GOALS.includes(s.id)).map((s) => stepRow(ports, s));
  holder.replaceChildren(el("gr-stack", { gap: "8", "data-goals": "" }, el("gr-card", {}, el("gr-stack", { gap: "0" }, ...rows))));
}

/** «Conceptos clave»: one row per concept, its name and its one line. */
export function concepts(ports) {
  const { w } = ports;
  return section(ports, "concepts", ...CONCEPTS.map((id) =>
    row(ports, { "data-concept": id }, w(`concept.${id}.title`), w(`concept.${id}.line`), "#" + conceptView(id))));
}

/** «Plugins»: every installed plugin's guide, its name and how many steps it has. */
export function plugins(ports, guides) {
  const { w, titleOf } = ports;
  const list = pluginGuides(guides);
  if (!list.length) return null; // an empty section is not shown
  const count = (g) => (!g.steps ? w("no_guide") : g.steps.length === 1 ? w("step_count") : w("steps_count", { n: g.steps.length }));
  return section(ports, "plugins", ...list.map((g) =>
    row(ports, { "data-guide": g.name }, titleOf(g), count(g), "#" + encodeURIComponent(g.name))));
}

/** Areyto's home drawn into `holder`: the hero card, then the three sections in Hector's order. */
export function drawHome(ports, holder, { journey, guides, steps, permissions = null }) {
  const parts = [heroCard(ports), gettingStarted(ports, journey, steps, permissions), concepts(ports), plugins(ports, guides)];
  holder.replaceChildren(ports.el("gr-stack", { gap: "40" }, ...parts.filter(Boolean)));
}
