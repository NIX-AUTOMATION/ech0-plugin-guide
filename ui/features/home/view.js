/**
 * Areyto › home (guide 2.2.0): the page, in Graphite's components only (gr-row, gr-stack, gr-section-title, gr-icon,
 * gr-button) and the Marketplace's hero card (its gradient and its line, the class the screen styles).
 *
 * The page's tools come in as ports ({el, w, go, titleOf, act}): nothing here reaches ECH0 on its own.
 *   el(tag, attrs, ...kids)  Graphite's elements, texts by textContent
 *   w(key, values)           a word of ui/i18n.json in the owner's language
 *   go(to)                   the shell's navigation
 *   titleOf(guide)           a plugin's public name
 *   act(finished)            the journey's «Seguir» / «Volver a empezar» (it starts or restarts it, then opens it)
 */
import { CONCEPTS, conceptView, journeyFinished, pluginGuides, stepNote, stepRows, stepView, stepsDone } from "./domain.js";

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

/** «Primeros pasos»: the journey's progress with «Seguir» or «Volver a empezar», then one row per step. */
export function gettingStarted(ports, journey, steps) {
  const { el, w, act } = ports;
  if (!journey) return null;
  const finished = journeyFinished(journey);
  const button = el("gr-button", { slot: "end", variant: finished ? "ghost" : "primary", "data-act": "journey", onclick: () => act(finished) },
    finished ? w("start_over") : w("continue"));
  const head = el("gr-row", { wrap: true, flush: true, "data-row": "journey" }, w("journey"),
    el("span", { slot: "sub" }, finished ? w("finished") : w("progress", { n: stepsDone(journey), total: journey.total || steps.length })), button);
  const rows = stepRows(journey, steps).map((s) => {
    const note = stepNote(s);
    const attrs = { "data-step": s.id, ...(s.state === "done" ? { status: "good", "status-label": w("finished") } : {}) };
    return row(ports, attrs, w(`step.${s.id}`), note && s.state !== "done" ? w(note) : "", "#" + stepView(s.id));
  });
  return section(ports, "getting_started", head, ...rows);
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
export function drawHome(ports, holder, { journey, guides, steps }) {
  const parts = [heroCard(ports), gettingStarted(ports, journey, steps), concepts(ports), plugins(ports, guides)];
  holder.replaceChildren(ports.el("gr-stack", { gap: "40" }, ...parts.filter(Boolean)));
}
