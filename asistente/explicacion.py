"""Explicaciones del sistema experto.

- ``explicar_por_que``: mientras se pregunta, qué regla se está intentando
  demostrar y qué premisas lleva ya cumplidas.
- ``explicar_como``: al final, el árbol de reglas que lleva a cada acción.
"""

from __future__ import annotations

from asistente.motor import BaseConocimiento, Consulta, Disparo, Resultado, texto_hecho


def explicar_por_que(base: BaseConocimiento, hecho: str, consulta: Consulta) -> str:
    """«¿Por qué me lo preguntas?»: sube por la pila de reglas en curso."""
    lineas = [f"Te pregunto «{base.preguntas.get(hecho, hecho)}» porque lo necesito para demostrar:"]
    en_curso = {r.entonces for r in consulta.pila} | {hecho}
    for regla in reversed(consulta.pila):          # de la regla más cercana a la meta final
        marcas = []
        for premisa in regla.si:
            if consulta.hechos.get(premisa) is True:
                marcas.append(f"{premisa} ✓")      # ya cumplida
            elif premisa in en_curso:
                marcas.append(f"{premisa} ?")      # la que se está averiguando
            else:
                marcas.append(f"{premisa} ·")      # pendiente
        lineas.append(f"- Regla {regla.id}: si [{', '.join(marcas)}] entonces {regla.entonces}")
    return "\n".join(lineas)


def explicar_como(base: BaseConocimiento, traza: list[Disparo], hechos: dict[str, bool]) -> str:
    """«¿Cómo lo has concluido?»: árbol de reglas hasta las respuestas del usuario."""
    por_conclusion = {d.regla.entonces: d.regla for d in traza}
    acciones = [c for c in por_conclusion if c in base.acciones]
    if not acciones:
        return "No se ha concluido ninguna acción."

    def arbol(hecho: str, nivel: int) -> list[str]:
        sangria = "    " * nivel
        regla = por_conclusion.get(hecho)
        if regla is None:                           # hecho primitivo: lo contestó el usuario
            return [f"{sangria}- {hecho}: respondido «si»"]
        lineas = [f"{sangria}- {hecho}  [regla {regla.id}]"]
        for premisa in regla.si:
            lineas += arbol(premisa, nivel + 1)
        return lineas

    lineas = []
    for accion in acciones:
        lineas.append(f"Acción: {texto_hecho(base, accion)}")
        lineas += arbol(accion, 1)
        lineas.append("")
    return "\n".join(lineas).rstrip()


def formatear_resultado(base: BaseConocimiento, resultado: Resultado) -> str:
    conclusiones = [d.regla.entonces for d in resultado.traza]
    diagnosticos = [c for c in conclusiones if c not in base.acciones and c not in base.preguntas]
    acciones = [c for c in conclusiones if c in base.acciones]

    lineas = ["Diagnósticos deducidos: " + (", ".join(diagnosticos) if diagnosticos else "ninguno")]
    if acciones:
        lineas.append("Acciones recomendadas:")
        lineas += [f"- {base.acciones[a]}" for a in acciones]
    else:
        lineas.append("Acciones recomendadas: ninguna")
    if resultado.conflicto:
        lineas.append(f"Aviso: {resultado.conflicto}")
    return "\n".join(lineas)
