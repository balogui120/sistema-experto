"""Sistema experto de diagnóstico y control difuso para el huerto (lechuga).

El paquete se organiza en tres responsabilidades separadas:

- conocimiento: reglas, preguntas y hechos incompatibles en YAML.
- diagnóstico: motor de inferencia, explicación y validación.
- control: controlador difuso, simulación y gráficas.

La única puerta de entrada es ``cli.py``.
"""

__all__ = [
    "motor",
    "explicacion",
    "validador",
    "difuso",
    "simulacion",
    "graficas",
]
