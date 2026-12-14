"""Motor de inferencia del sistema experto.

Carga la base de conocimiento desde YAML y ejecuta encadenamiento hacia delante
y hacia atrás con estrategias de resolución de conflictos. No contiene
síntomas, umbrales ni diagnósticos: todo el conocimiento vive en el YAML.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

RUTA_BASE = Path(__file__).resolve().parent.parent / "conocimiento" / "reglas.yaml"
RUTA_CASOS = Path(__file__).resolve().parent.parent / "conocimiento" / "casos.yaml"


@dataclass
class Regla:
    id: str
    si: list[str]
    entonces: str
    prioridad: int


@dataclass
class BaseConocimiento:
    preguntas: dict[str, str]
    incompatibles: list[list[str]]
    acciones: dict[str, str]
    reglas: list[Regla]


@dataclass
class Disparo:
    regla_id: str
    premisas: list[str]
    conclusion: str
    prioridad: int
    especificidad: int


@dataclass
class Resultado:
    hechos: dict[str, bool]
    traza: list[Disparo]
    conflicto: str | None = None


def cargar_base(ruta: str | Path | None = None) -> BaseConocimiento:
    ruta = Path(ruta) if ruta else RUTA_BASE
    with open(ruta, encoding="utf-8") as f:
        datos = yaml.safe_load(f) or {}
    reglas = [
        Regla(
            id=str(r["id"]),
            si=list(r.get("si", [])),
            entonces=str(r["entonces"]),
            prioridad=int(r.get("prioridad", 0)),
        )
        for r in datos.get("reglas", [])
    ]
    return BaseConocimiento(
        preguntas=dict(datos.get("preguntas", {})),
        incompatibles=[list(p) for p in datos.get("incompatibles", [])],
        acciones=dict(datos.get("acciones", {})),
        reglas=reglas,
    )


def cargar_casos(ruta: str | Path | None = None) -> list[dict[str, Any]]:
    ruta = Path(ruta) if ruta else RUTA_CASOS
    with open(ruta, encoding="utf-8") as f:
        datos = yaml.safe_load(f) or {}
    return list(datos.get("casos", []))


def es_accion(base: BaseConocimiento, hecho: str) -> bool:
    return hecho in base.acciones


def texto_hecho(base: BaseConocimiento, hecho: str) -> str:
    if hecho in base.acciones:
        return base.acciones[hecho]
    if hecho in base.preguntas:
        return base.preguntas[hecho]
    return hecho


def hechos_preguntables(base: BaseConocimiento) -> set[str]:
    concluidos = {r.entonces for r in base.reglas}
    return set(base.preguntas.keys()) - concluidos


def _normalizar_respuesta(valor: Any) -> bool | None:
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, str):
        v = valor.strip().lower()
        if v in ("si", "sí", "s", "true", "1"):
            return True
        if v in ("no", "n", "false", "0"):
            return False
    return None


def _contradice_incompatible(base: BaseConocimiento, hechos: dict[str, bool], hecho: str, valor: bool) -> str | None:
    if not valor:
        return None
    for par in base.incompatibles:
        if hecho in par:
            for otro in par:
                if otro != hecho and hechos.get(otro) is True:
                    return f"{hecho} incompatible con {otro}"
    return None


def establecer_hecho(base: BaseConocimiento, hechos: dict[str, bool], hecho: str, valor: bool) -> str | None:
    conflicto = _contradice_incompatible(base, hechos, hecho, valor)
    if conflicto:
        return conflicto
    hechos[hecho] = valor
    # si un hecho es verdadero, sus incompatibles quedan descartados
    if valor is True:
        for par in base.incompatibles:
            if hecho in par:
                for otro in par:
                    if otro != hecho and otro not in hechos:
                        hechos[otro] = False
    return None


def regla_disponible(regla: Regla, hechos: dict[str, bool]) -> bool | None:
    """True si dispara, False si es imposible, None si faltan datos."""
    for premisa in regla.si:
        valor = hechos.get(premisa)
        if valor is False:
            return False
        if valor is None:
            return None
    return True


def _clave_estrategia(regla: Regla, estrategia: str) -> tuple:
    if estrategia == "especificidad":
        return (-len(regla.si), -regla.prioridad, regla.id)
    # prioridad por defecto
    return (-regla.prioridad, -len(regla.si), regla.id)


def encadenar_adelante(
    base: BaseConocimiento,
    hechos_iniciales: dict[str, bool] | None = None,
    estrategia: str = "prioridad",
) -> Resultado:
    hechos: dict[str, bool] = dict(hechos_iniciales or {})
    traza: list[Disparo] = []
    disparadas: set[str] = set()
    conflicto: str | None = None

    cambio = True
    while cambio:
        cambio = False
        candidatas: list[Regla] = []
        for regla in base.reglas:
            if regla.id in disparadas:
                continue
            estado = regla_disponible(regla, hechos)
            if estado is True and hechos.get(regla.entonces) is not True:
                candidatas.append(regla)
        if not candidatas:
            break
        candidatas.sort(key=lambda r: _clave_estrategia(r, estrategia))
        regla = candidatas[0]
        disparadas.add(regla.id)
        # si la conclusión contradice un incompatible ya conocido, se registra
        c = _contradice_incompatible(base, hechos, regla.entonces, True)
        if c:
            conflicto = conflicto or f"Regla {regla.id}: {c}"
            # no se asienta la conclusión contradictoria, pero se marca disparada
            continue
        hechos[regla.entonces] = True
        traza.append(
            Disparo(
                regla_id=regla.id,
                premisas=list(regla.si),
                conclusion=regla.entonces,
                prioridad=regla.prioridad,
                especificidad=len(regla.si),
            )
        )
        cambio = True
    return Resultado(hechos=hechos, traza=traza, conflicto=conflicto)


def reglas_aplicables(base: BaseConocimiento, hechos: dict[str, bool]) -> list[Regla]:
    res = []
    for regla in base.reglas:
        estado = regla_disponible(regla, hechos)
        if estado is not False and hechos.get(regla.entonces) is not True:
            # desconocida o ya lista; nos interesan las que aún pueden aportar
            if estado is None or estado is True:
                res.append(regla)
    return res


def seleccionar_pregunta(
    base: BaseConocimiento,
    hechos: dict[str, bool],
    estrategia: str = "prioridad",
) -> str | None:
    """Devuelve el siguiente hecho preguntable desconocido relevante."""
    preguntables = hechos_preguntables(base)
    candidatas: list[tuple[tuple, str]] = []
    for regla in base.reglas:
        if hechos.get(regla.entonces) is True:
            continue
        estado = regla_disponible(regla, hechos)
        if estado is False:
            continue
        desconocidas_preg = [p for p in regla.si if hechos.get(p) is None and p in preguntables]
        desconocidas_total = [p for p in regla.si if hechos.get(p) is None]
        if not desconocidas_preg:
            continue
        clave = _clave_estrategia(regla, estrategia)
        # desempate: preferir reglas con menos incógnitas para preguntar antes lo más cercano
        candidatas.append((clave + (len(desconocidas_total),), desconocidas_preg[0]))
    if not candidatas:
        # fallback: cualquier preguntable desconocido
        for p in base.preguntas:
            if p in preguntables and hechos.get(p) is None:
                return p
        return None
    candidatas.sort(key=lambda x: x[0])
    return candidatas[0][1]


def reglas_que_concluyen(base: BaseConocimiento, hecho: str) -> list[Regla]:
    return [r for r in base.reglas if r.entonces == hecho]


def reglas_que_usan(base: BaseConocimiento, hecho: str) -> list[Regla]:
    return [r for r in base.reglas if hecho in r.si]


def puede_deducirse(base: BaseConocimiento, hecho: str, hechos: dict[str, bool], estrategia: str = "prioridad") -> bool:
    """Encadenamiento hacia atrás simplificado: ¿el hecho es alcanzable?"""
    if hechos.get(hecho) is True:
        return True
    if hechos.get(hecho) is False:
        # si es false, solo deducible si alguna regla lo concluye (caso raro)
        pass
    for regla in reglas_que_concluyen(base, hecho):
        if all(puede_deducirse_premisa(base, p, hechos, estrategia, set()) for p in regla.si):
            return True
    return False


def puede_deducirse_premisa(
    base: BaseConocimiento,
    hecho: str,
    hechos: dict[str, bool],
    estrategia: str,
    visitados: set[str],
) -> bool:
    if hechos.get(hecho) is True:
        return True
    if hechos.get(hecho) is False:
        return False
    if hecho in visitados:
        return False
    visitados.add(hecho)
    # si es preguntable, se considera potencialmente obtenible
    if hecho in base.preguntas and not reglas_que_concluyen(base, hecho):
        return True
    reglas = reglas_que_concluyen(base, hecho)
    if not reglas:
        # desconocido y sin regla/pregunta: inalcanzable como verdadero
        return False
    for regla in reglas:
        if all(puede_deducirse_premisa(base, p, hechos, estrategia, set(visitados)) for p in regla.si):
            return True
    return False


def diagnosticar_interactivo(
    base: BaseConocimiento,
    estrategia: str = "prioridad",
    entrada: callable = input,
    salida: callable = print,
) -> Resultado:
    hechos: dict[str, bool] = {}
    traza: list[Disparo] = []
    preguntar = hechos_preguntables(base)

    while True:
        # propagar
        res = encadenar_adelante(base, hechos, estrategia)
        hechos = res.hechos
        # añadir disparos nuevos a traza acumulada
        vistos = {(d.regla_id, d.conclusion) for d in traza}
        for d in res.traza:
            if (d.regla_id, d.conclusion) not in vistos:
                traza.append(d)
                vistos.add((d.regla_id, d.conclusion))

        objetivo = seleccionar_pregunta(base, hechos, estrategia)
        if objetivo is None:
            return Resultado(hechos=hechos, traza=traza, conflicto=res.conflicto)

        pregunta = base.preguntas.get(objetivo, objetivo)
        while True:
            salida(f"\n{pregunta} (si/no/porque/como/salir)")
            resp = entrada("> ").strip().lower()
            if resp in ("salir", "q", "exit", "quit"):
                return Resultado(hechos=hechos, traza=traza, conflicto=res.conflicto)
            if resp in ("porque", "por que", "porqué", "¿por que?", "¿por qué?", "por qué", "¿porque?"):
                from asistente.explicacion import explicar_por_que

                salida(explicar_por_que(base, objetivo, hechos, estrategia))
                continue
            if resp in ("como", "cómo", "¿como?", "¿cómo?"):
                from asistente.explicacion import explicar_como

                salida(explicar_como(base, traza, hechos))
                continue
            valor = _normalizar_respuesta(resp)
            if valor is None:
                salida("Responde si, no, porque, como o salir.")
                continue
            conflicto = establecer_hecho(base, hechos, objetivo, valor)
            if conflicto:
                salida(f"Respuesta incompatible: {conflicto}. Se mantiene el hecho anterior.")
                continue
            # si respondemos no, nada más; si si, propagar en bucle
            break


def ejecutar_caso(base: BaseConocimiento, caso: dict[str, Any], estrategia: str = "prioridad") -> Resultado:
    hechos: dict[str, bool] = {}
    respuestas = caso.get("respuestas", {}) or {}
    for hecho, valor in respuestas.items():
        v = _normalizar_respuesta(valor)
        if v is not None:
            hechos[hecho] = v
    # todo lo preguntable no indicado se considera no (según README/casos)
    preguntables = hechos_preguntables(base)
    for hecho in preguntables:
        if hecho not in hechos:
            hechos[hecho] = False
    # también marcar como no premisas preguntables que aparezcan como preguntas? ya cubierto
    return encadenar_adelante(base, hechos, estrategia)
