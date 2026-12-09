"""Punto de entrada único del proyecto.

Las cuatro órdenes previstas son:

- diagnosticar: ejecutar el sistema experto.
- simular: ejecutar la simulación del controlador difuso.
- validar: revisar la base de conocimiento.
- probar: pasar los casos de ``conocimiento/casos.yaml``.

De momento solo está definida la estructura de la línea de comandos; la
lógica se implementará en las siguientes sesiones.
"""

from __future__ import annotations

import argparse


def construir_parser() -> argparse.ArgumentParser:
    """Crea el parser con las cuatro órdenes del proyecto."""
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Sistema experto y control difuso para el huerto (lechuga).",
    )
    subparsers = parser.add_subparsers(dest="orden", required=True)

    subparsers.add_parser(
        "diagnosticar",
        help="Ejecuta el sistema experto sobre un caso.",
    )
    subparsers.add_parser(
        "simular",
        help="Ejecuta la simulación y la comparación de controladores.",
    )
    subparsers.add_parser(
        "validar",
        help="Valida reglas, ciclos e incompatibilidades.",
    )
    subparsers.add_parser(
        "probar",
        help="Ejecuta todos los casos de conocimiento/casos.yaml.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la aplicación."""
    parser = construir_parser()
    args = parser.parse_args(argv)
    print(f"La orden '{args.orden}' todavía no está implementada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
