# Explicación de `asistente/difuso.py` (para empezar desde cero)

## La idea general

`asistente/difuso.py` es un “cerebro” pequeño que decide **cuántos minutos regar al día** (0 a 30). No usa una fórmula tipo `si humedad < 35 entonces riega 20`, sino **lógica difusa**: permite estados intermedios (“un poco seco”, “medio caluroso”) y mezcla varias reglas a la vez para dar una salida suave.

Entradas (números normales, “crisp”):
- `humedad_suelo`: 0–100 % (`difuso.py:56-57`)
- `temperatura_aire`: 0–40 °C (`difuso.py:58`)

Salida:
- `minutos` de riego: 0–30 (`difuso.py:59`)

## 1) Funciones de pertenencia (la pieza básica)

Un “conjunto difuso” se define con una función que responde: **¿cuánto pertenece este valor a esta etiqueta?** El resultado va de 0 a 1.
- 0 = no pertenece
- 1 = pertenece totalmente
- 0.5 = pertenece “a medias”

El archivo define dos formas (`difuso.py:18-40`):

- **Triangular** `triangular(x,a,b,c)`: sube en línea recta de 0 (en `a`) a 1 (en `b`) y baja a 0 (en `c`). Sirve para categorías con un “pico” claro.
- **Trapezoidal** `trapecio(x,a,b,c,d)`: sube 0→1 (a-b), se queda en 1 en la meseta (b-c), baja 1→0 (c-d). Sirve cuando hay un rango donde estás “totalmente” dentro.

`_recortar` (`difuso.py:14-15`) solo limita el valor al rango permitido (por ejemplo, una humedad -5 se trata como 0).

## 2) Fuzzificación: convertir número → grados

`fuzzificar_humedad` (`difuso.py:62-68`) toma la humedad y calcula 3 grados:
- `seca` = `trapecio(h, -1, 0, 20, 40)`: totalmente seca hasta 20%, deja de ser seca en 40%.
- `humeda` = `triangular(h, 25, 50, 75)`: pico en 50%.
- `encharcada` = `trapecio(h, 60, 80, 100, 101)`: empieza en 60%, totalmente encharcada desde 80%.

Los valores -1 y 101 son un truco para que en los bordes (0 y 100) la meseta quede plana.

Importante: se **solapan**. Ejemplo real: humedad 30 → `seca=0.5, humeda=0.2, encharcada=0.0` (está algo seca y un poco húmeda a la vez). Eso es lo que da suavidad.

`fuzzificar_temperatura` (`difuso.py:71-77`) hace lo mismo con 0–40 °C:
- `fria` trapecio (-1,0,8,15), `templada` triangular (10,20,28), `calurosa` trapecio (24,32,40,41).

## 3) La salida también es difusa

`pertenencia_salida` (`difuso.py:80-92`) define cuánto un valor `x` (minutos) pertenece a:
- `nada`: **singleton en 0** → vale 1 solo si `x == 0.0`, si no 0. (Decisión importante: si “nada” fuera un trapecio con ancho, su centro no sería 0 y saldría riego aunque la regla dijera “nada”.)
- `poco`: triangular (2,7,12)
- `medio`: triangular (8,15,22)
- `mucho`: trapecio (18,24,30,31)

## 4) Reglas (la “base de conocimiento” difusa)

`REGLAS_DIFUSAS` (`difuso.py:95-108`) tiene 9 reglas, la rejilla completa humedad×temperatura:
- seca + fria→poco, seca + templada→medio, seca + calurosa→mucho
- humeda + fria→nada, humeda + templada→nada, humeda + calurosa→poco
- encharcada + cualquiera→nada

Idea conservadora: si el suelo ya está húmedo/encharcado no se riega (y esto se relaciona con el riesgo de mildiu del proyecto).

## 5) Inferencia Mamdani (combinar reglas)

`inferir` (`difuso.py:111-131`) hace esto:
1. Fuzzifica humedad y temperatura (`ph`, `pt`).
2. Para cada regla calcula su **fuerza de disparo**: `grado = min(ph[et_h], pt[et_t])`. El `min` modela el “Y” (la regla se cumple tanto como su condición más débil).
3. Agrega por salida con `max`: si varias reglas proponen la misma salida (ej. varias dan “nada”), se queda con la más fuerte. Se guarda en `activaciones` (`nada/poco/medio/mucho`).
4. Defuzzifica para obtener un número.

## 6) Defuzzificación por centroide

`desfuzzificar_centroide` (`difuso.py:134-156`) convierte esas activaciones en un solo número:
- Recorre `x` de 0 a 30 min en pasos de 0.1.
- Para cada `x` calcula cuánto “apoya” la salida: recorta cada conjunto por su activación (`min(activacion, pertenencia_salida(...))`) y une con `max`.
- Calcula el centro de gravedad: `sum(x*mu) / sum(mu)`. Es como el “punto de equilibrio” del área resultante.

Por eso el singleton de `nada` funciona: si solo `nada` está activa, únicamente `x=0` tiene peso → el centroide es 0.0 exacto.

## 7) Ejemplo completo (real, del código)

`humedad=30, temperatura=26`:
- Fuzzificación: `humedad -> seca=0.5, humeda=0.2, encharcada=0`; `temp -> fria=0, templada=0.25, calurosa=0.25`.
- Reglas que disparan (las demás dan 0): seca+templada→medio con `min(0.5,0.25)=0.25`; seca+calurosa→mucho con 0.25; humeda+templada→nada con 0.2; humeda+calurosa→poco con 0.2.
- Activaciones agregadas: `nada=0.2, poco=0.2, medio=0.25, mucho=0.25`.
- Centroide combina “un poco de nada/poco” con “medio/mucho” → **~16.8 min**.

Otro: `humedad=50, temperatura=20` → totalmente `humeda` y `templada` → regla humeda+templada da `nada=1.0` → **0.0 min**.

## 8) Cómo se usa

- `calcular_minutos_riego(h,t)` (`difuso.py:159-161`) es la función cómoda que devuelve solo los minutos.
- `cli.py` la usa en `simular` y `asistente/simulacion.py` la compara contra un controlador on-off de referencia bajo el mismo escenario horario (misma semilla), midiendo entre otras cosas horas encharcado con 10–17 °C (riesgo de mildiu).
- `ResultadoDifuso` guarda también las pertenencias/activaciones, por si se quiere explicar la decisión.

Nota: los rangos y funciones son una propuesta didáctica (no calibrada en campo), y eso está declarado en el README.
