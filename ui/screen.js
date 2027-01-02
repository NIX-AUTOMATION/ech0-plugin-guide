/**
 * Guía's screen, /v1/guias (the ficha's `full_access.panel`, which nix-ui's shell loads): the panel script
 * ECH0 loads while Guide runs on this computer. It registers one screen at its top level and draws everything with
 * the Graphite pieces the shell already uses; every text goes in with textContent (ech0Shell.el).
 *
 *   /v1/guias             Areyto's home (guide 2.2.0, Hector 30-dec-2026; ui/features/home): the Marketplace's hero
 *                         card, then «Primeros pasos» («Conecta tu IA», «Dar permisos», «Primeros objetivos»; 2.4.0),
 *                         «Conceptos clave» and «Plugins» (each installed plugin's guide), rows with a name and ›
 *   /v1/guias#objetivos   «Primeros objetivos» (guide 2.4.0, Hector 2-jan-2027): the journey's goals, each where it stands
 *   /v1/guias#recorrido   the first journey: gr-steps (static, hero), a main button and «Saltar» on every step
 *   /v1/guias#recorrido/<step>  the journey opened on that step (a row of «Primeros pasos»)
 *   /v1/guias#concepto/<id>     one key concept's page (ui/features/concepts), its words static in ui/i18n.json
 *   /v1/guias#<name>      one plugin's guide (gr-steps with Atrás, Siguiente, Listo; «Llévame ahí» opens its place)
 *
 * Beside the chat (guide 2.3.0, Hector 31-dec-2026; ui/features/surface): `guias` is a surface (surfaces.json), so the
 * AI opens it there, moves to a key concept's page and opens one plugin's guide by its name (`abrir`). There a tap on
 * one of its rows draws that page in the same place and the screen never retitles the chat: the address of the page
 * under it never changes.
 *
 * Its words are ui/i18n.json (the same file Guide's card on Inicio reads). The journey is nix.guide v1
 * (window.ech0.guide); the guides are Guide's own reading (window.ech0.plugins.guides(): nix.guide v1 guides.all).
 * While the journey is open it asks for it again every 3 seconds: on «Conecta tu IA» the step is done as soon as an AI
 * connects, on «Haz tu primer plugin con tu IA» its three rows tick as the AI writes the plugin, the person installs it
 * and the AI uses it (plan M2.4), and on the other steps the screen follows a step the AI moved in the chat
 * (welcome_step, plan M2.3). «Compártelo en el Marketplace» (plan M2.5) explains and links only: it reads
 * publishing.author once when it shows, to offer «Publicar» to a creator and «Quiero ser creador» to anyone else.
 */
(function () {
  "use strict";

  const shell = window.ech0Shell;
  const { el, go, say, fail, state } = shell;
  const api = window.ech0;
  const NAME = "guide";
  const HOUSE = "nix";
  const STEPS = ["about", "plugins", "ai", "make", "share", "more"];
  // Where the seller sign-up happens (nix.cm), as Marketplace › Publicar has it: opened in the person's browser by their
  // click on «Quiero ser creador», never by itself.
  const PORTAL = "https://www.nix.cm/my/ech0";
  // Steps that wait on the screen for what happens elsewhere: the screen does not jump on when they are done by
  // themselves (it says so and waits for «Seguir»).
  const WAITING = ["ai", "make"];
  const toast = (o) => window.Graphite.toast(o);

  // Layout only, inline as the shell's own screens do (no colours but the theme's own words).
  const CENTER = "margin:0;text-align:center";
  const LINES = "margin:0;text-align:center;color:var(--text-soft)";
  const BOX = "width:min(100%,520px);text-align:start";

  let wordsRead = null;
  /** ui/i18n.json, read once. */
  function words() {
    if (!wordsRead) {
      wordsRead = fetch(api.plugins.pageUrl(NAME, "ui/i18n.json")).then((r) => {
        if (!r.ok) throw new Error(say("Guía no pudo leer sus textos", "Guide could not read its words"));
        return r.json();
      });
      wordsRead.catch(() => { wordsRead = null; });
    }
    return wordsRead;
  }

  /** One text in the owner's language, its {placeholders} filled. */
  const wordOf = (T) => (key, values) => {
    let text = say(T.es[key], T.en[key]);
    for (const [k, v] of Object.entries(values || {})) text = text.split(`{${k}}`).join(String(v));
    return text;
  };

  // NIX's plugins in the plan's order (the journey's step 2, as Plugins › «De NIX» lists them), UI last.
  const NIX_ORDER = ["guide", "memory", "artifacts", "agent", "chat", "nix-marketplace", "nix-ui"];
  const nameOf = (w, T, name) => (T.es[`name.${name}`] ? w(`name.${name}`) : name);
  /** A plugin's name as people read it: Guide's own words for NIX's, else its ech0.json's title, else its name. */
  const titleOf = (w, T, g) => (T.es[`name.${g.name}`] || !g.title ? nameOf(w, T, g.name) : say(g.title.es, g.title.en));

  // How a view moves and names itself: on its own page, the shell's; beside the chat, in place (render's `hereOf`).
  const here0 = { go, retitle: (text) => shell.retitle(text) };

  // ── the first journey ────────────────────────────────────────────────────────────────────────────────────────
  // The journey is read again when it changes, never on a clock (reactive rule 3): Guide says `journey.changed` on the
  // live channel for every write (the screen's, the AI's), and the AI's door and the account say when an AI connects.
  const JOURNEY_SAYS = new Set(["nix.guide", "nix.mcp", "nix.account"]);
  let poll = null;
  function stopPolling() { if (poll) { poll(); poll = null; } }
  function onJourney(fn) {
    const live = window.ech0 && window.ech0.live;
    if (!live || typeof live.on !== "function") return () => {};
    let timer = 0;
    const off = live.on((event) => {
      if (!event || (event.kind !== "resync" && !JOURNEY_SAYS.has(event.contract))) return;
      clearTimeout(timer);
      timer = setTimeout(fn, 300);
    });
    return () => { clearTimeout(timer); off(); };
  }

  async function journeyView(holder, T, openOn = "", { go } = here0) {
    const w = wordOf(T);
    let j = await api.guide.journey();
    if (j.status === "new" || j.status === "offered") j = await api.guide.start();
    const [guides, server] = await Promise.all([api.plugins.guides().catch(() => []), api.publishing.server().catch(() => null)]);

    const at = Math.max(0, STEPS.indexOf(openOn || j.step || "more"));
    const steps = el("gr-steps", { static: true, hero: true, step: String(at), label: w("journey"),
      "progress-label": say("Paso {n} de {total}", "Step {n} of {total}") });
    const sections = STEPS.map((id) => el("section", { heading: w(`step.${id}`), "data-step": id }));
    const sectionOf = (id) => sections[STEPS.indexOf(id)];
    const stateOf = (id) => (j.steps.find((s) => s.id === id) || {}).state || "todo";
    const showDone = () => sections.forEach((s, k) => s.toggleAttribute("done", stateOf(STEPS[k]) !== "todo"));

    let shown = at;
    /** The page back at its top, so a step opens with its heading and the progress in view (the shell scrolls in its
     *  own .scroll; a phone may scroll the window). */
    function toTop() {
      const sh = document.getElementById("shell");
      const sc = sh && sh.shadowRoot ? sh.shadowRoot.querySelector(".scroll") : null;
      if (sc) sc.scrollTop = 0;
      if (typeof window.scrollTo === "function") window.scrollTo(0, 0);
    }
    function move(i) {
      stopPolling();
      shown = i;
      if (typeof steps.goTo === "function") steps.goTo(i); else steps.setAttribute("step", String(i));
      toTop();
      if (STEPS[i] === "ai") watchAI(); else follow();
      if (STEPS[i] === "make") drawMake();
      if (STEPS[i] === "share") drawShare();
      if (STEPS[i] === "more") drawMore();
    }
    /** The AI walks the same journey (welcome_step): when it moves on, the screen goes where the journey is now.
     *  Not on «Conecta tu IA», which shows «Conectada» and waits for «Seguir». */
    function follow() {
      stopPolling();
      poll = onJourney(async () => {
        if (sections[0].isConnected === false) { stopPolling(); return; }
        let now;
        try { now = await api.guide.journey(); } catch (_) { return; /* read again on the next change */ }
        const was = j.step;
        j = { ...j, ...now };
        showDone();
        if (STEPS[shown] === "make") drawMake();
        if (STEPS[shown] === "more") drawMore();
        if (now.status === "on" && now.step && now.step !== was && !WAITING.includes(STEPS[shown])) move(STEPS.indexOf(now.step));
      });
    }

    /** One step marked; finishing says «Listo. Construye tu mundo.», unless Inicio's card is about to say it. */
    async function mark(id, how, quiet = false) {
      const before = j.status;
      try { j = { ...j, ...(await api.guide.mark({ step: id, state: how })) }; } catch (e) { fail(e); return false; }
      showDone();
      if (!quiet && j.status === "done" && before !== "done") toast({ message: w("end"), tone: "good" });
      return true;
    }
    /** Where a step moves on to: the first step still to do (a step done again from «Sigue aprendiendo» does not walk
     *  through the done ones), «Sigue aprendiendo» when none is left. */
    const next = (id) => {
      const todo = STEPS.findIndex((s) => s !== id && stateOf(s) === "todo");
      return todo >= 0 ? todo : STEPS.indexOf("more");
    };
    const buttons = (...items) => el("gr-stack", { direction: "row", gap: "12", wrap: true, justify: "center" }, ...items);
    const skip = (id, after) => el("gr-button", { variant: "text", "data-act": "skip", onclick: async () => {
      if (await mark(id, "skipped")) after();
    } }, w("skip"));
    const onward = (id, label = w("continue")) => el("gr-button", { variant: "primary", "data-act": "continue", onclick: async () => {
      if (await mark(id, "done")) move(next(id));
    } }, label);
    const hero = (id, lead) => el("gr-hero", { heading: w(`step.${id}`), lead });
    const line = (text) => el("p", { class: "s-note", style: CENTER }, text);

    // 1. Qué es ECH0
    sections[0].append(el("gr-stack", { gap: "28", align: "center" }, hero("about", w("about.1")),
      el("gr-stack", { gap: "12", align: "center" }, el("p", { style: LINES }, w("about.2")), el("p", { style: LINES }, w("about.3"))),
      buttons(onward("about"), skip("about", () => move(next("about"))))));

    // 2. Tus plugins de NIX: only what really is a plugin in this version (the guides the core read, and the ones ECH0's
    // download carries), each in its real state: ready, an update ready, offline on the copy that came with ECH0, or
    // removed by the owner («Volver a instalar»). The check for newer versions never holds «Seguir».
    const mine = guides.filter((g) => g.author === HOUSE && g.name !== "ech0");
    const carried = (await api.marketplace.bundled().catch(() => ({ packages: [] }))).packages || [];
    // In the plan's order, each once (Guía, Memoria, Artefactos, Agente, Chat, Marketplace); any other after them.
    const rank = (name) => (NIX_ORDER.includes(name) ? NIX_ORDER.indexOf(name) : NIX_ORDER.length);
    const names = [...new Set([...mine.map((g) => g.name), ...carried.map((c) => c.name)])].sort((a, b) => rank(a) - rank(b));
    const rowsBox = el("gr-stack", { gap: "0" });
    const rowsCard = el("gr-card", { style: BOX }, rowsBox);
    let check = null;
    // Each plugin is its row (the name and one line) with its button under it, as Plugins › «De NIX» does, so on a
    // phone the line keeps its width.
    const item = (name, row, button) => el("div", { "data-plugin": name }, row,
      button ? el("gr-stack", { direction: "row", gap: "8", wrap: true, style: "padding-bottom:16px" }, button) : null);
    function drawRows() {
      const rows = names.map((name) => {
        const g = mine.find((x) => x.name === name);
        const c = carried.find((x) => x.name === name);
        // Its own title, as Ajustes › Areyto names it (Guide's words for the six it knows), so no plugin needs a line here.
        const shown = g ? titleOf(w, T, g) : nameOf(w, T, name);
        const found = check && (check.updates || []).find((u) => u.name === name && u.available);
        if (!g && c && (c.state === "removed" || c.state === "missing")) {
          return item(name, el("gr-row", { wrap: true }, shown, el("span", { slot: "sub" }, [w("plugins.verified"), c.version].join(" · "))),
            el("gr-button", { variant: "ghost", onclick: async () => {
              try { await api.marketplace.reinstall({ name }); c.state = "installed"; drawRows(); } catch (e) { fail(e); }
            } }, w("plugins.reinstall")));
        }
        const offline = check && check.online === false && c && c.state === "installed";
        const sub = [w("plugins.verified"), found ? w("plugins.update") : ""].filter(Boolean).join(" · ");
        return item(name, el("gr-row", { wrap: true, status: "good", "status-label": w("plugins.ready", { version: (g && g.version) || (c && c.version) || "" }) },
          shown, el("span", { slot: "sub" }, offline ? `${sub}. ${w("plugins.offline")}` : sub)),
          found ? el("gr-button", { variant: "primary", onclick: async () => {
            try { window.ech0Install.confirm((await api.marketplace.confirmUpdate({ name })).confirmation); } catch (e) { fail(e); }
          } }, w("plugins.update_now")) : null);
      });
      rowsBox.replaceChildren(...rows);
      rowsCard.toggleAttribute("hidden", !rows.length);
    }
    drawRows();
    api.marketplace.updateCheck().then((found) => { check = found; drawRows(); }, () => { /* the rows stay as they are */ });
    sections[1].append(el("gr-stack", { gap: "28", align: "center" }, hero("plugins", w("plugins.lead")),
      rowsCard,
      el("gr-button", { variant: "text", onclick: () => go("/v1/tienda#autor/nix") }, w("plugins.store")),
      buttons(onward("plugins"), skip("plugins", () => move(next("plugins"))))));

    // 3. Conecta tu IA: today's «Para Claude · Para ChatGPT · Para otra IA»; done by itself once one connects.
    const status = el("p", { class: "s-note", style: CENTER, role: "status" }, w("ai.waiting"));
    const joined = el("gr-alert", { tone: "good", hidden: true });
    const connect = window.ech0ConnectAI;
    const choicesBox = el("div", {});
    const drawChoices = () => {
      if (!connect || !server || !server.url) { choicesBox.replaceChildren(); return; }
      choicesBox.replaceChildren(el("gr-stack", { gap: "16", align: "center" },
        connect.offNotice ? connect.offNotice(server, async () => {
          try { const now = await api.publishing.server(); if (now) Object.assign(server, now); } catch (_) { /* as it was */ }
          drawChoices();
        }, true) : null, connect.choices(server)));
    };
    drawChoices();
    const aiNext = onward("ai");
    const aiLater = el("gr-button", { variant: "ghost", hidden: true, onclick: async () => { if (await mark("ai", "later")) move(next("ai")); } }, w("ai.later"));
    function showAI(ai, arriving) {
      const connected = ai && ai.connected;
      aiNext.toggleAttribute("hidden", !connected);
      aiLater.toggleAttribute("hidden", !(ai && ai.offline) || connected);
      choicesBox.toggleAttribute("hidden", !!connected);
      status.toggleAttribute("hidden", !!connected);
      joined.toggleAttribute("hidden", !connected);
      if (connected) joined.setAttribute("heading", arriving ? w("ai.already") : w("ai.connected", { name: ai.name || say("tu IA", "your AI") }));
      status.textContent = ai && ai.offline ? w("ai.offline") : w("ai.waiting");
    }
    showAI(j.ai, true);
    function watchAI() {
      stopPolling();
      if (j.ai && j.ai.connected) return;
      poll = onJourney(async () => {
        if (!sectionOf("ai").isConnected && sectionOf("ai").isConnected !== undefined) { stopPolling(); return; }
        try { const now = await api.guide.journey(); j = now; showDone(); showAI(now.ai, false); if (now.ai && now.ai.connected) stopPolling(); }
        catch (_) { /* read again on the next change */ }
      });
    }
    sectionOf("ai").append(el("gr-stack", { gap: "28", align: "center" }, hero("ai", w("ai.lead")), status, joined, choicesBox,
      buttons(aiNext, aiLater, skip("ai", () => move(next("ai"))))));

    // 4. Haz tu primer plugin con tu IA (plan M2.4): the request to copy for the AI, then three rows that tick from
    // what is really there (journey.get's `make`): a plugin of the local store ready, installed after the journey
    // started («Instalar»: the person's click, through the same confirmation as Plugins › «Hechos con tu IA»), and one
    // of its tools answering the AI. With no AI connected, or where plugins cannot run, it says so; «Seguir luego» and
    // «Saltar» work in every state.
    const makeBox = el("gr-stack", { gap: "20", align: "center", style: BOX });
    const makeNext = onward("make");
    const makeLater = el("gr-button", { variant: "ghost", "data-act": "later", onclick: async () => { if (await mark("make", "later")) move(next("make")); } }, w("make.later"));
    const tick = (on, label) => el("gr-row", on ? { wrap: true, status: "good", "status-label": w("finished") } : { wrap: true }, label);
    async function copyPrompt() {
      const text = w("make.prompt");
      try { await navigator.clipboard.writeText(text); toast({ message: w("make.copied") }); } catch (_) { toast({ message: text }); }
    }
    async function installLocal(name) {
      // plugin-maker's sources.install asks the person itself, through the security check (SEAMS 14:35: it replaced
      // 0.35.0's packages.confirm_local sheet); the journey's watch sees the install and ticks the row.
      try { await api.call("nix.maker", 1, "sources.install", { name, lang: document.documentElement.lang || undefined }); }
      catch (e) { fail(e); }
    }
    function drawMake() {
      const m = j.make || {};
      const done = !!m.used || stateOf("make") === "done";
      makeNext.toggleAttribute("hidden", !done);
      makeLater.toggleAttribute("hidden", done);
      if (!(j.ai && j.ai.connected) && !m.written && !done) {
        makeBox.replaceChildren(el("gr-alert", { tone: "neutral", heading: w("make.no_ai") }),
          el("gr-button", { variant: "primary", "data-act": "connect", onclick: () => move(STEPS.indexOf("ai")) }, w("make.connect")));
        return;
      }
      const parts = [];
      if (!done) {
        parts.push(el("gr-card", { heading: w("make.ask"), style: BOX }, el("gr-stack", { gap: "16" },
          el("p", { style: "margin:0;white-space:pre-line", "data-prompt": "" }, w("make.prompt")),
          el("gr-stack", { direction: "row", gap: "8", wrap: true }, el("gr-button", { variant: "ghost", "data-act": "copy", onclick: copyPrompt }, w("make.copy"))))));
      }
      const install = !done && m.written && !m.installed && m.install
        ? el("gr-stack", { direction: "row", gap: "8", wrap: true, style: "padding-bottom:16px" },
          el("gr-button", { variant: "primary", "data-act": "install", onclick: () => installLocal(m.install) }, w("make.install")))
        : null;
      parts.push(el("gr-card", { style: BOX }, el("gr-stack", { gap: "0" },
        tick(done || !!m.written, w("make.written")),
        el("div", { "data-row": "install" }, tick(done || !!m.installed, w("make.installed")), install),
        tick(done, w("make.used")))));
      if (done) parts.push(el("gr-alert", { tone: "good", heading: w("make.end") }));
      else if (m.installed) parts.push(line(w("make.not_seen")));
      makeBox.replaceChildren(...parts);
    }
    drawMake();
    sectionOf("make").append(el("gr-stack", { gap: "28", align: "center" }, hero("make", w("make.lead")), makeBox,
      el("gr-button", { variant: "text", onclick: () => go("/v1/tienda") }, w("make.store")),
      buttons(makeNext, makeLater, skip("make", () => move(next("make"))))));

    // 5. Compártelo en el Marketplace (plan M2.5): it explains and links, nothing more. «Mira lo que hizo NIX» opens
    // Marketplace › NIX. Someone who already is a creator (publishing.author: this computer publishes, or the store
    // already approved their handle and only connecting this computer or its e-mail is left) gets «Publicar», which
    // opens Marketplace › Publicar, where publishing asks exactly as it always did; anyone else reads how to become one,
    // and «Quiero ser creador» opens nix.cm's page in their browser. It names no plugin to publish (the practice plugin
    // least of all) and nothing opens or is sent without the person's click. Done on «Seguir», or on «No quiero
    // publicar», which says where publishing waits.
    let authorRead = null;
    const author = () => (authorRead = authorRead || api.marketplace.author().catch(() => null));
    const creator = (a) => !!a && (a.can_publish === true || (typeof a.handle === "string" && a.handle !== "" && a.state !== "gone"));
    // A creator sees the two ways on as buttons; anyone else reads the one line first, in a card with them.
    const shareBox = el("div", { style: BOX });
    const toNix = el("gr-button", { variant: "ghost", "data-act": "nix", onclick: () => go("/v1/tienda#autor/nix") }, w("share.nix"));
    function shareParts(a) {
      if (a === undefined) return [buttons(toNix)];
      if (creator(a)) {
        return [buttons(toNix, el("gr-button", { variant: "ghost", "data-act": "publish", onclick: () => go("/v1/tienda#publicar") }, w("share.publish")))];
      }
      return [el("gr-card", {}, el("gr-stack", { gap: "16", align: "center" }, el("p", { style: CENTER }, w("share.not_creator")),
        buttons(toNix, el("gr-button", { variant: "ghost", "data-act": "creator", onclick: () => window.open(PORTAL, "_blank", "noopener") },
          el("gr-icon", { slot: "end", name: "external" }), w("share.become")))))];
    }
    async function drawShare() {
      if (!authorRead) shareBox.replaceChildren(...shareParts(undefined));
      const a = await author();
      shareBox.replaceChildren(...shareParts(a));
    }
    const decline = el("gr-button", { variant: "ghost", "data-act": "decline", onclick: async () => {
      if (await mark("share", "done")) { toast({ message: w("share.declined") }); move(next("share")); }
    } }, w("share.decline"));
    sectionOf("share").append(el("gr-stack", { gap: "28", align: "center" }, hero("share", w("share.lead")),
      shareBox,
      buttons(onward("share"), decline, skip("share", () => move(next("share"))))));

    // 6. Sigue aprendiendo en Areyto: what was left, each with «Hacerlo ahora» (the card only when something was).
    const leftBox = el("gr-stack", { gap: "0" });
    const leftCard = el("gr-card", { style: BOX }, leftBox);
    function drawMore() {
      const left = STEPS.filter((id) => id !== "more" && ["skipped", "later"].includes(stateOf(id)));
      leftBox.replaceChildren(...left.map((id) => el("gr-row", { wrap: true }, w("more.left", { step: w(`step.${id}`) }),
        el("gr-button", { slot: "end", variant: "ghost", onclick: () => move(STEPS.indexOf(id)) }, w("more.do_now")))));
      leftCard.toggleAttribute("hidden", !left.length);
    }
    drawMore();
    const finish = (to) => async () => { if (await mark("more", "done", to === "/v1/inicio")) go(to); };
    sectionOf("more").append(el("gr-stack", { gap: "28", align: "center" }, hero("more", w("more.lead")), leftCard,
      buttons(el("gr-button", { variant: "primary", "data-act": "guides", onclick: finish("/v1/guias") }, w("more.guides")),
        el("gr-button", { variant: "ghost", "data-act": "home", onclick: finish("/v1/inicio") }, w("more.home")),
        skip("more", () => go("/v1/inicio")))));

    showDone();
    steps.append(...sections);
    holder.replaceChildren(steps);
    if (STEPS[at] === "share") drawShare();
    if (STEPS[at] === "ai") watchAI(); else follow();
  }

  // ── Areyto's home and a key concept's page: their own feature modules ──────────────────────────────────────
  // ui/features/home (the hero card, «Primeros pasos», «Conceptos clave», «Plugins») and ui/features/concepts (one
  // concept's page), loaded once, with this version in their address so an update never keeps an old copy.
  const VERSION = "2.4.1";
  const feature = (path) => import(api.plugins.pageUrl(NAME, path) + "?v=" + VERSION);
  let homeRead = null;
  let surfaceRead = null;
  const surface = () => {
    if (!surfaceRead) {
      surfaceRead = feature("ui/features/surface/domain.js");
      surfaceRead.catch(() => { surfaceRead = null; });
    }
    return surfaceRead;
  };
  const home = () => {
    if (!homeRead) {
      homeRead = Promise.all([feature("ui/features/home/domain.js"), feature("ui/features/home/view.js")]);
      homeRead.catch(() => { homeRead = null; });
    }
    return homeRead;
  };
  // The hero card is the Marketplace's own (nix-marketplace ui/tienda.js `.s-ech0-card`, Hector 3-dec): the theme's
  // gradient upside down, the mark and one line (no name since 2.3.1). Its rules, once, under this plugin's class.
  function cardStyle(card) {
    if (document.getElementById(card + "-style")) return;
    document.head.append(el("style", { id: card + "-style" },
      `.${card} { display: grid; justify-items: center; gap: 24px; padding: 96px 24px; border-radius: var(--radius-row-lg, 16px);`
      + " text-align: center; color: var(--text); overflow: hidden;"
      + " background: linear-gradient(180deg, var(--backdrop-base, #000), var(--backdrop-arch, #7f735d)); }"
      + ` .${card} p { margin: 0; font-size: var(--gr-text-title2, 22px); font-weight: 300; letter-spacing: -0.01em; }`
      + ` .${card} gr-icon { width: 56px; height: 56px; font-size: 56px; --icon-size: 56px; }`));
  }

  /** What the system gave ECH0 (nix.permissions permissions.get, through the shell's window.ech0.system), or null when
   *  it cannot be read: «Dar permisos» then shows no state. */
  const permissionsRead = () => (api.system && typeof api.system.permissions === "function"
    ? api.system.permissions().catch(() => null) : Promise.resolve(null));

  async function homeView(holder, T, { go } = here0) {
    const w = wordOf(T);
    const [[domain, view], j, guides, permissions] = await Promise.all([home(), api.guide.journey().catch(() => null),
      api.plugins.guides().catch(() => []), permissionsRead()]);
    // Someone who already used ECH0 found Areyto: the one-time «Nuevo: Areyto» card on Inicio has done its job.
    if (j && j.status === "offered") api.guide.hide().catch(() => { /* the card stays; nothing else depends on it */ });
    cardStyle(view.CARD);
    view.drawHome({ el, w, go, titleOf: (g) => titleOf(w, T, g) }, holder,
      { journey: j, guides, steps: STEPS, permissions: domain.permissionsGiven(permissions) });
  }

  async function goalsView(holder, T, { go, retitle } = here0) {
    const w = wordOf(T);
    const [[, view], j] = await Promise.all([home(), api.guide.journey().catch(() => null)]);
    retitle(w("home.goals"));
    view.drawGoals({ el, w, go }, holder, { journey: j, steps: STEPS });
  }

  async function conceptView(id, holder, T, { retitle } = here0) {
    const w = wordOf(T);
    const view = await feature("ui/features/concepts/view.js");
    retitle(w(`concept.${id}.title`));
    view.drawConcept({ el, w }, holder, id);
  }

  // ── one plugin's guide ───────────────────────────────────────────────────────────────────────────────────────
  async function guideView(name, holder, T, { go, retitle } = here0) {
    const w = wordOf(T);
    const guides = await api.plugins.guides().catch(() => []);
    const g = guides.find((x) => x.name === name);
    const title = g ? titleOf(w, T, g) : nameOf(w, T, name);
    retitle(title);
    if (!g || !g.steps || !g.steps.length) {
      // No guide: what its creator says (its summary) and what its AI side offers (its tools), as the core read them.
      const summary = g && g.summary ? say(g.summary.es, g.summary.en) : "";
      const tools = (g && g.tools) || [];
      holder.replaceChildren(el("gr-stack", { gap: "32" }, el("gr-hero", { heading: title, align: "start" }),
        state("empty", w("no_guide")),
        summary ? el("gr-card", { heading: w("creator_says") }, el("p", { style: "margin:0;white-space:pre-line" }, summary)) : null,
        tools.length ? el("gr-card", { heading: w("ai_can") }, el("gr-stack", { gap: "0" },
          ...tools.map((t) => el("gr-row", { wrap: true }, t.name, el("span", { slot: "sub" }, t.description))))) : null));
      return;
    }
    const place = (p) => {
      if (typeof p !== "string") return null;
      if (p.startsWith("/v1/")) return p;
      return name === NAME && p.startsWith("#") ? "/v1/guias" + p : null; // a fragment of the plugin's own screen
    };
    const steps = el("gr-steps", { label: title, "back-label": w("back"), "next-label": w("next"), "finish-label": w("done") },
      ...g.steps.map((s) => {
        const to = place(s.place);
        return el("section", { heading: say(s.title.es, s.title.en) }, el("gr-stack", { gap: "20" },
          el("p", { style: "margin:0;white-space:pre-line" }, say(s.text.es, s.text.en)),
          to ? el("gr-button", { variant: "ghost", onclick: () => go(to) }, w("take_me")) : null));
      }));
    steps.addEventListener("gr-finish", () => go("#"));
    holder.replaceChildren(el("gr-stack", { gap: "32" },
      el("gr-hero", { heading: title, lead: count(g), align: "start" }), steps));

    function count(x) { return x.steps.length === 1 ? w("step_count") : w("steps_count", { n: x.steps.length }); }
  }

  // ── beside the chat (ui/features/surface) ────────────────────────────────────────────────────────────────────
  const frames = new WeakMap(); // a frame's page → the frame, for the AI's action
  /** The frame drawn again on another view, in the same place (beside the chat, where the AI's action runs). */
  async function redraw(frame, view) {
    frame.page.replaceChildren();
    if (frame.dock) frame.dock.replaceChildren();
    if (frame.end) frame.end.replaceChildren();
    await render(view, frame);
  }
  /** The views' way to move and name themselves: beside the chat a fragment of this screen is drawn in place and the
   *  chat keeps its title; on its own page, the shell's. */
  function hereOf(frame, domain) {
    if (!frame.inSide) return here0;
    return {
      go: (to) => {
        const v = domain.inPlace(to, true);
        return v === null ? go(to) : redraw(frame, v);
      },
      retitle: (text) => { frame.title = text; },
    };
  }
  const notOpen = () => new Error(say("Areyto no está abierto.", "Areyto is not open."));
  const actions = {
    /** «abrir»: one installed plugin's guide, by its public name or its name, drawn in the same place. */
    async abrir({ nombre = "" } = {}, { root } = {}) {
      const frame = root && frames.get(root);
      if (!frame || !root.isConnected) throw notOpen();
      const [T, domain, guides] = await Promise.all([words(), surface(), api.plugins.guides().catch(() => [])]);
      const w = wordOf(T);
      const found = domain.guideNamed(guides, nombre, (g) => titleOf(w, T, g));
      if (found.several) {
        const names = found.several.join(", ");
        throw new Error(say(`Hay varios: ${names}. Di cuál.`, `There are several: ${names}. Say which.`));
      }
      if (found.none) throw new Error(say(`No hay un plugin «${nombre}».`, `There is no plugin “${nombre}”.`));
      await redraw(frame, found.name);
      return say(`Guía de «${found.title}» abierta.`, `“${found.title}” guide open.`);
    },
  };

  async function render(view, frame) {
    stopPolling();
    frames.set(frame.page, frame);
    const [, step] = /^recorrido(?:\/([a-z]+))?$/.exec(view || "") || [];
    const journey = /^recorrido(\/[a-z]+)?$/.test(view || "") && (!step || STEPS.includes(step));
    // The frame first (the shell shows it as soon as render returns); the page fills the holder once read.
    frame.title = journey ? say("Tu primer recorrido", "Your first journey") : say("Areyto", "Areyto");
    // One plugin's guide and a concept's page go back to Areyto; the journey keeps the menu (≡), as every main screen does.
    if (view && !journey) { frame.back = "#"; frame.backLabel = say("Areyto", "Areyto"); }
    const holder = el("div", {}, state("loading"));
    frame.page.append(holder);
    const [T, domain] = await Promise.all([words(), surface()]);
    const here = hereOf(frame, domain);
    if (journey) return journeyView(holder, T, step || "", here);
    if (view === "objetivos") return goalsView(holder, T, here);
    const concept = /^concepto\/([a-z]+)$/.exec(view || "");
    if (concept && T.es[`concept.${concept[1]}.title`]) return conceptView(concept[1], holder, T, here);
    if (view) return guideView(view, holder, T, here);
    return homeView(holder, T, here);
  }

  shell.screen("guias", { title: "Areyto", render, leave: stopPolling, cache: false, actions });
  // Its line in the side menu and its app on the Home, right under the Marketplace (Hector, 27-dec-2026); its row in
  // Ajustes › Ayuda stays (`section`).
  shell.nav({ value: "guias", label: { es: "Areyto", en: "Areyto" }, after: "tienda" });
})();
