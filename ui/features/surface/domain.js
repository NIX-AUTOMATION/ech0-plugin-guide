/**
 * Areyto beside the chat (guide 2.3.0, Hector 31-dec-2026): the domain of the slice, with no page in it.
 *
 * Areyto's screen is a surface (surfaces.json): the AI opens it beside the chat, moves to its places and opens one
 * plugin's guide by its name (`abrir`). Beside the chat a tap on a row draws its page in the same place, so the address
 * of the page under it never changes.
 */
import { pluginGuides } from "../home/domain.js?v=2.4.1";

/** A name as people say it: no accents, no capitals, no spaces around it. */
export const plain = (text) => String(text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

/** The installed plugin's guide called `wanted` (its public title or its name), in the home's order: the one with that
 *  title or name, else the only one whose title or name holds it. {name, title}, {several: [titles]} or {none: true}. */
export function guideNamed(guides, wanted, titleOf) {
  const want = plain(wanted);
  if (!want) return { none: true };
  const rows = pluginGuides(guides).map((g) => ({ name: g.name, title: String(titleOf(g) || g.name) }));
  const exact = rows.filter((r) => plain(r.title) === want || plain(r.name) === want);
  const some = exact.length ? exact : rows.filter((r) => plain(r.title).includes(want) || plain(r.name).includes(want));
  if (some.length === 1) return some[0];
  if (!some.length) return { none: true };
  return { several: some.map((r) => r.title) };
}

/** Where a tap goes, beside the chat: a fragment of this screen («#<view>») is its view drawn in the same place; anything
 *  else (another screen, or the screen on its own page) is null, the shell's own navigation. */
export function inPlace(to, inSide) {
  if (!inSide || typeof to !== "string" || !to.startsWith("#")) return null;
  return to.slice(1);
}
