"""Guide's card on Inicio (ctx.set_card, served as `nix.cards@1 get`; nix-ui draws it), built from the journey's state with the
words of ui/i18n.json, the same file Guide's screen reads. Data only: the core draws it.

- on: «Tu primer recorrido» · «Paso 3 de 4: Conecta tu IA» · the progress line · «Seguir» · «Ocultar»;
- done, only while ECH0 runs where it finished: «Listo. Construye tu mundo.» · «Ver las Guías» · «Cerrar»;
- offered (someone who already used ECH0): «Nuevo: Guías» · its line · «Ver las Guías» · «Ahora no»;
- new, skipped or hidden: no card (Inicio shows the core's own «Conecta tu IA» while no AI is connected).
"""

from __future__ import annotations

from . import rules

JOURNEY = "/v1/guias#recorrido"
GUIDES = "/v1/guias"
HIDE = "journey.hide"


def word(texts: dict, key: str, **values: object) -> dict:
    """One text in both languages (`texts`: {es, en}, as adapters/words.py reads them), its {placeholders} filled (a
    value may itself be {es, en})."""
    out = {}
    for lang in ("es", "en"):
        text = texts[lang][key]
        for name, value in values.items():
            text = text.replace("{" + name + "}", str(value[lang] if isinstance(value, dict) else value))
        out[lang] = text
    return out


def build(texts: dict, state: dict, finished_now: bool) -> dict | None:
    def say(key: str, **values: object) -> dict:
        return word(texts, key, **values)

    status = state["status"]
    if status == rules.ON:
        step = rules.current(state)
        card = {"title": say("journey"), "done": rules.resolved(state), "total": len(rules.STEPS),
                "next": {"label": say("continue"), "href": JOURNEY}, "close": {"label": say("card.hide"), "op": HIDE}}
        if step is not None:
            card["text"] = say("card.step", n=rules.STEPS.index(step) + 1, total=len(rules.STEPS),
                                step=say(f"step.{step}"))
        return card
    if status == rules.DONE and finished_now:
        return {"title": say("end"), "next": {"label": say("card.see_guides"), "href": GUIDES},
                "close": {"label": say("card.close"), "op": HIDE}}
    if status == rules.OFFERED:
        return {"title": say("card.new"), "text": say("card.new_text"),
                "next": {"label": say("card.see_guides"), "href": GUIDES},
                "close": {"label": say("card.not_now"), "op": HIDE}}
    return None
