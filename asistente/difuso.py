"""Controlador difuso para los minutos de riego.

Responsabilidades previstas:

- Definir las variables difusas de entrada: humedad del suelo y temperatura
  del aire.
- Definir la variable de salida: minutos de riego al día.
- Implementar la fuzzificación, la inferencia y la desfuzzificación.
- Exponer una función de control reutilizable por ``simulacion.py``.

Los rangos y etiquetas propuestos por el dosier son:

- Humedad del suelo: 0-100 %, {seco, húmedo, encharcado}.
- Temperatura del aire: 0-40 °C, {fría, templada, calurosa}.
- Tiempo de riego: 0-30 min, {nada, poco, medio, mucho}.
"""

# TODO: definir conjuntos difusos y reglas difusas.
# TODO: implementar fuzzificación, inferencia y desfuzzificación.
