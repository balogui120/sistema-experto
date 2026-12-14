"""Explicaciones del sistema experto.

Genera textos de "por qué" (por qué se pide un dato) y "cómo" (cómo se llegó
a una conclusión) a partir de la base y la traza del motor.
"""

from __future__ import annotations

from typing import Any

from asistente.motor import BaseConocimiento, Disparo, reglas_que_concluyen, reglas_que_usan, texto_hecho


def _fmt_regla(base: BaseConocimiento, regla) -> str:
    premisas = ", ".join(regla.si)
    return f"{regla.id}: si [{premisas}] entonces {regla.entonces} (prioridad {regla.prioridad})"


def explicar_por_que(
    base: BaseConocimiento,
    objetivo: str,
    hechos: dict[str, bool],
    estrategia: str = "prioridad",
) -> str:
    """Explica por qué se pregunta un hecho."""
    lineas: list[str] = []
    pregunta = base.preguntas.get(objetivo)
    if pregunta:
        lineas.append(f"Se pregunta '{objetivo}' porque: {pregunta}")
    else:
        lineas.append(f"Se pregunta '{objetivo}'.")

    candidatas = []
    for regla in reglas_que_usan(base, objetivo):
        if hechos.get(regla.entonces) is True:
            continue
        # regla aún potencialmente útil
        imposible = any(hechos.get(p) is False for p in regla.si)
        if imposible:
            continue
        desconocidas = [p for p in regla.si if hechos.get(p) is None]
        if objetivo in desconocidas:
            candidatas.append(regla)

    if not candidatas:
        lineas.append("No hay reglas pendientes que necesiten este hecho ahora mismo.")
        return "\n".join(lineas)

    # ordenar igual que el motor
    if estrategia == "especificidad":
        candidatas.sort(key=lambda r: (-len(r.si), -r.prioridad, r.id))
    else:
        candidatas.sort(key=lambda r: (-r.prioridad, -len(r.si), r.id))

    lineas.append("Reglas que lo necesitan:")
    for regla in candidatas[:5]:
        destino = regla.entonces
        desc = texto_hecho(base, destino)
        lineas.append(f"- {_fmt_regla(base, regla)}")
        if desc != destino:
            lineas.append(f"  objetivo: {desc}")
        faltan = [p for p in regla.si if hechos.get(p) is None and p != objetivo]
        if faltan:
            lineas.append(f"  faltaría también: {', '.join(faltan)}")
    return "\n".join(lineas)


def _buscar_disparos(traza: list[Disparo], hecho: str) -> list[Disparo]:
    return [d for d in traza if d.conclusion == hecho]


def explicar_como(
    base: BaseConocimiento,
    traza: list[Disparo],
    hechos: dict[str, bool] | None = None,
    conclusion: str | None = None,
) -> str:
    """Explica cómo se llegó a las conclusiones (o a una en concreto)."""
    hechos = hechos or {}
    if conclusion:
        return _explicar_conclusion(base, traza, hechos, conclusion, set())

    if not traza:
        return "No se ha disparado ninguna regla todavía."

    lineas: list[str] = ["Se llegó a las conclusiones aplicando estas reglas:"]
    for d in traza:
        desc = texto_hecho(base, d.conclusion)
        lineas.append(f"- {d.regla_id}: {', '.join(d.premisas)} => {d.conclusion}")
        if desc != d.conclusion:
            lineas.append(f"  conclusión: {desc}")
    # resumen de conclusiones finales
    conclusiones = [d.conclusion for d in traza]
    acciones = [c for c in conclusiones if c in base.acciones]
    diagnosticos = [c for c in conclusiones if c not in base.acciones and c not in base.preguntas]
    if diagnosticos:
        lineas.append("Hechos/diagnósticos deducidos: " + ", ".join(dict.fromkeys(diagnosticos)))
    if acciones:
        lineas.append("Acciones recomendadas: " + ", ".join(dict.fromkeys(acciones)))
    return "\n".join(lineas)


def _explicar_conclusion(
    base: BaseConocimiento,
    traza: list[Disparo],
    hechos: dict[str, bool],
    conclusion: str,
    visitados: set[str],
) -> str:
    if conclusion in visitados:
        return f"{conclusion}: (ya explicado)"
    visitados.add(conclusion)

    disparos = _buscar_disparos(traza, conclusion)
    if not disparos:
        if hechos.get(conclusion) is True and conclusion in base.preguntas:
            return f"{conclusion}: respondido por el usuario como 'si'."
        if hechos.get(conclusion) is False:
            return f"{conclusion}: respondido por el usuario como 'no'."
        if hechos.get(conclusion) is True:
            return f"{conclusion}: hecho conocido."
        return f"No hay una derivación registrada para '{conclusion}'."

    lineas: list[str] = []
    for d in disparos:
        lineas.append(f"{conclusion} se obtuvo por {d.regla_id}:")
        lineas.append(f"  premisas: {', '.join(d.premisas)}")
        for premisa in d.premisas:
            if premisa in base.preguntas and not _buscar_disparos(traza, premisa):
                valor = "si" if hechos.get(premisa) is True else "no" if hechos.get(premisa) is False else "desconocido"
                texto = base.preguntas.get(premisa, premisa)
                lineas.append(f"  - {premisa} = {valor} (pregunta: {texto})")
            else:
                sub = _explicar_conclusion(base, traza, hechos, premisa, set(visitados))
                for sl in sub.splitlines():
                    lineas.append(f"  - {sl}")
        desc = texto_hecho(base, conclusion)
        if desc != conclusion:
            lineas.append(f"  significado: {desc}")
    return "\n".join(lineas)


def formatear_resultado(base: BaseConocimiento, resultado, mostrar_como: bool = False) -> str:
    hechos = resultado.hechos
    traza = resultado.traza
    lineas: list[str] = []

    diagnosticos = []
    acciones = []
    vistos_diag = set()
    vistos_acc = set()
    for d in traza:
        c = d.conclusion
        if c in base.acciones:
            if c not in vistos_acc:
                acciones.append(c)
                vistos_acc.add(c)
        elif c not in base.preguntas:
            if c not in vistos_diag:
                diagnosticos.append(c)
                vistos_diag.add(c)

    # incluir también conclusiones verdaderas no en traza (p.ej. iniciales) no aplica
    if diagnosticos:
        lineas.append("Diagnósticos / hechos deducidos:")
        for d in diagnosticos:
            lineas.append(f"- {d}")
    else:
        lineas.append("Diagnósticos / hechos deducidos: ninguno")

    if acciones:
        lineas.append("Acciones recomendadas:")
        for a in acciones:
            lineas.append(f"- {a}: {base.acciones.get(a, a)}")
    else:
        lineas.append("Acciones recomendadas: ninguna")

    if resultado.conflicto:
        lineas.append(f"Aviso: {resultado.conflicto}")

    if mostrar_como:
        lineas.append("")
        lineas.append(explicar_como(base, traza, hechos))
    return "\n".join(lineas)
