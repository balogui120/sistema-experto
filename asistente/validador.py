"""Validador de la base de conocimiento.

Comprueba premisas huérfanas, ciclos, reglas potencialmente no disparables
e incoherencias en incompatibles. Trabaja solo con la estructura del YAML.
"""

from __future__ import annotations

from dataclasses import dataclass

from asistente.motor import BaseConocimiento, _contradice_incompatible, cargar_base


@dataclass
class Hallazgo:
    tipo: str  # "error" | "aviso"
    mensaje: str


def _grafo_dependencias(base: BaseConocimiento) -> dict[str, set[str]]:
    grafo: dict[str, set[str]] = {}
    for regla in base.reglas:
        for premisa in regla.si:
            grafo.setdefault(premisa, set()).add(regla.entonces)
            grafo.setdefault(regla.entonces, set())
    return grafo


def detectar_ciclos(base: BaseConocimiento) -> list[list[str]]:
    grafo = _grafo_dependencias(base)
    color: dict[str, int] = {n: 0 for n in grafo}
    pila: list[str] = []
    ciclos: list[list[str]] = []

    def dfs(nodo: str) -> None:
        color[nodo] = 1
        pila.append(nodo)
        for vec in grafo.get(nodo, set()):
            if vec not in color:
                color[vec] = 0
            if color[vec] == 0:
                dfs(vec)
            elif color[vec] == 1:
                if vec in pila:
                    idx = pila.index(vec)
                    ciclos.append(pila[idx:] + [vec])
        pila.pop()
        color[nodo] = 2

    for nodo in list(grafo.keys()):
        if color.get(nodo, 0) == 0:
            dfs(nodo)
    # deduplicar ciclos por conjunto ordenado
    vistos = set()
    unicos = []
    for c in ciclos:
        clave = tuple(c)
        if clave not in vistos:
            vistos.add(clave)
            unicos.append(c)
    return unicos


def premisas_huerfanas(base: BaseConocimiento) -> list[tuple[str, str]]:
    concluidos = {r.entonces for r in base.reglas}
    preguntables = set(base.preguntas.keys())
    huerfanas = []
    for regla in base.reglas:
        for premisa in regla.si:
            if premisa not in preguntables and premisa not in concluidos:
                huerfanas.append((regla.id, premisa))
    return huerfanas


def acciones_sin_descripcion(base: BaseConocimiento) -> list[str]:
    faltan = []
    for regla in base.reglas:
        c = regla.entonces
        if c.startswith("accion_") and c not in base.acciones:
            faltan.append(c)
    return sorted(set(faltan))


def conclusiones_huerfanas_en_acciones(base: BaseConocimiento) -> list[str]:
    # acciones declaradas que ninguna regla produce
    concluidas = {r.entonces for r in base.reglas}
    return sorted([a for a in base.acciones if a not in concluidas])


def incompatibles_invalidos(base: BaseConocimiento) -> list[str]:
    problemas = []
    hechos_conocidos = set(base.preguntas.keys()) | {r.entonces for r in base.reglas}
    vistos = set()
    for par in base.incompatibles:
        if not isinstance(par, list) or len(par) != 2:
            problemas.append(f"Entrada incompatible mal formada: {par!r}")
            continue
        a, b = par[0], par[1]
        clave = tuple(sorted((str(a), str(b))))
        if clave in vistos:
            problemas.append(f"Par incompatible duplicado: {a} / {b}")
        vistos.add(clave)
        if a == b:
            problemas.append(f"Hecho incompatible consigo mismo: {a}")
        for h in (a, b):
            if h not in hechos_conocidos:
                problemas.append(f"Hecho incompatible desconocido en la base: {h}")
    return problemas


def reglas_con_conclusion_incompatible(base: BaseConocimiento) -> list[str]:
    """Reglas cuya conclusión choca con una premisa propia vía incompatibles."""
    problemas = []
    for regla in base.reglas:
        for premisa in regla.si:
            conflicto = _contradice_incompatible(base, {p: True for p in regla.si}, regla.entonces, True)
            # revisar directamente
        for par in base.incompatibles:
            if regla.entonces in par:
                otro = par[1] if par[0] == regla.entonces else par[0]
                if otro in regla.si:
                    problemas.append(
                        f"Regla {regla.id}: la conclusión '{regla.entonces}' es incompatible con la premisa '{otro}'"
                    )
    return problemas


def reglas_imposibles_por_incompatibles(base: BaseConocimiento) -> list[str]:
    problemas = []
    for regla in base.reglas:
        premisas = regla.si
        for i, a in enumerate(premisas):
            for b in premisas[i + 1:]:
                for par in base.incompatibles:
                    if (a in par and b in par and a != b):
                        problemas.append(
                            f"Regla {regla.id}: premisas incompatibles entre sí: '{a}' y '{b}'"
                        )
    return problemas


def reglas_no_disparables(base: BaseConocimiento) -> list[str]:
    """Detecta reglas cuya conclusión nunca puede obtenerse por premisas imposibles."""
    # Heurística conservadora: solo marca casos evidentes (premisas incompatibles
    # o premisas huérfanas). No prueba satisfacibilidad completa.
    problemas = []
    huerfanas = {(rid, p) for rid, p in premisas_huerfanas(base)}
    imposibles = {p.split(":")[0].replace("Regla ", "").strip() for p in reglas_imposibles_por_incompatibles(base)}
    for regla in base.reglas:
        malas = [p for p in regla.si if (regla.id, p) in huerfanas]
        if malas:
            problemas.append(f"Regla {regla.id}: premisa(s) sin origen ni pregunta: {', '.join(malas)}")
        if regla.id in imposibles:
            problemas.append(f"Regla {regla.id}: contiene premisas mutuamente incompatibles")
    # regla cuya conclusión es preguntable sin sentido? no aplica aquí
    return problemas


def hechos_preguntables_sin_uso(base: BaseConocimiento) -> list[str]:
    usados = set()
    for r in base.reglas:
        usados.update(r.si)
    return sorted([p for p in base.preguntas if p not in usados])


def validar_base(base: BaseConocimiento | None = None) -> list[Hallazgo]:
    if base is None:
        base = cargar_base()
    hallazgos: list[Hallazgo] = []

    for rid, premisa in premisas_huerfanas(base):
        hallazgos.append(Hallazgo("error", f"Premisa huérfana en {rid}: '{premisa}' no tiene pregunta ni regla que la concluya"))

    for ciclo in detectar_ciclos(base):
        hallazgos.append(Hallazgo("error", f"Ciclo detectado: {' -> '.join(ciclo)}"))

    for a in acciones_sin_descripcion(base):
        hallazgos.append(Hallazgo("error", f"Conclusión de acción sin descripción en 'acciones': {a}"))

    for problema in incompatibles_invalidos(base):
        hallazgos.append(Hallazgo("error", f"Incompatible inválido: {problema}"))

    for problema in reglas_con_conclusion_incompatible(base):
        hallazgos.append(Hallazgo("error", problema))

    for problema in reglas_imposibles_por_incompatibles(base):
        hallazgos.append(Hallazgo("error", problema))

    for accion in conclusiones_huerfanas_en_acciones(base):
        hallazgos.append(Hallazgo("aviso", f"Acción declarada pero ninguna regla la produce: {accion}"))

    for hecho in hechos_preguntables_sin_uso(base):
        hallazgos.append(Hallazgo("aviso", f"Pregunta declarada pero no usada en ninguna regla: {hecho}"))

    # detectar ids de regla duplicados
    vistos: set[str] = set()
    for regla in base.reglas:
        if regla.id in vistos:
            hallazgos.append(Hallazgo("error", f"ID de regla duplicado: {regla.id}"))
        vistos.add(regla.id)

    return hallazgos


def formatear_hallazgos(hallazgos: list[Hallazgo]) -> str:
    if not hallazgos:
        return "Base de conocimiento válida: no se encontraron problemas."
    errores = [h for h in hallazgos if h.tipo == "error"]
    avisos = [h for h in hallazgos if h.tipo == "aviso"]
    lineas = [f"Hallazgos: {len(errores)} error(es), {len(avisos)} aviso(s)"]
    for h in hallazgos:
        prefijo = "ERROR" if h.tipo == "error" else "AVISO"
        lineas.append(f"- [{prefijo}] {h.mensaje}")
    return "\n".join(lineas)
