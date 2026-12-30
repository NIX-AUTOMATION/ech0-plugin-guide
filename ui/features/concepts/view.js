/**
 * Areyto › a key concept's page (guide 2.2.0, Hector 30-dec-2026): its name and what it is, in plain words, in
 * Graphite's components only (gr-hero at the start, as a plugin's guide opens, and gr-card). The words are static,
 * in ui/i18n.json (`concept.<id>.title`, `.line`, `.text`); nothing is read from ECH0.
 *
 * Ports: {el, w}. The screen sets the page's title and its way back to Areyto.
 */

/** The concept `id`'s page drawn into `holder`. */
export function drawConcept(ports, holder, id) {
  const { el, w } = ports;
  holder.replaceChildren(el("gr-stack", { gap: "32", "data-concept": id },
    el("gr-hero", { heading: w(`concept.${id}.title`), lead: w(`concept.${id}.line`), align: "start" }),
    el("gr-card", {}, el("p", { style: "margin:0;white-space:pre-line" }, w(`concept.${id}.text`)))));
}
