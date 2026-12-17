# Sistema experto y control difuso: Huerto (lechuga)

Proyecto de la asignatura de Sistemas Expertos y Control Difuso. El programa
diagnostica plagas y enfermedades de la lechuga a partir de lo que se observa
en la planta, recomienda medidas no químicas y explica en qué reglas se basa.
Incluye además un controlador difuso para decidir los minutos de riego al día.

El conocimiento del tema está sacado del **Dosier de reglas · Huerto**, que
resume la guía de gestión integrada de plagas de hortícolas de hoja. El motor
no contiene síntomas, umbrales ni diagnósticos: todo eso vive en los YAML.

## Estado del proyecto

| Parte | Estado |
|---|---|
| Estructura del repositorio | Hecha |
| Base de conocimiento (`reglas.yaml`) | Hecha |
| Casos de prueba (`casos.yaml`) | Hechos |
| Motor de inferencia y explicaciones | Implementado |
| Validador de la base | Implementado |
| Controlador difuso, simulación y gráficas | Implementado |
| Órdenes del CLI | Implementadas |

Las cuatro órdenes (`diagnosticar`, `simular`, `validar`, `probar`) están
implementadas en `cli.py`.

## Requisitos e instalación

Requisitos:

- Python 3.10 o superior.
- `pip` y, recomendablemente, un entorno virtual.
- Las dependencias de `requirements.txt`: `PyYAML`, `numpy` y `matplotlib`.

Instalación desde la carpeta del proyecto:

```bash
cd sistema-experto
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

En Windows, la activación del entorno es:

```powershell
.venv\Scripts\activate
```

Comprobación rápida:

```bash
python3 cli.py --help
```

Debe mostrar las cuatro órdenes: `diagnosticar`, `simular`, `validar` y
`probar`.

## Uso

### Diagnosticar

```bash
python3 cli.py diagnosticar --estrategia prioridad
```

El programa hace preguntas de sí o no sobre lo que se ve en la planta. El
usuario puede responder `si` o `no`. Durante las preguntas se puede pedir una
explicación; al final se puede pedir el razonamiento completo:

- `porque`: explica por qué se está preguntando ese hecho y qué regla lo
  necesita.
- `salir`: termina el diagnóstico.
- `como` (solo al final): explica cómo se ha llegado a las conclusiones,
  nombrando las reglas utilizadas. Durante las preguntas no está disponible
  porque todavía no se ha concluido ninguna acción.

La estrategia se elige al ejecutar con `--estrategia prioridad` o
`--estrategia especificidad` (por defecto `prioridad`):

- **Prioridad:** atiende primero las reglas con mayor `prioridad`.
- **Especificidad:** atiende primero las reglas con más premisas.

Las dos estrategias llegan a las mismas conclusiones: lo que cambia es el
**orden**. Hacia delante cambia qué regla se dispara primero (y el orden de la
traza); hacia atrás cambia qué meta se intenta demostrar antes y, por tanto, en
qué orden se hacen las preguntas.

El diagnóstico muestra todas las plagas y acciones aplicables, no solo la
primera. Esto es importante porque una planta puede tener trips y mildiu a la
vez.

### Validar la base

```bash
python3 cli.py validar
```

Comprueba:

- premisas huérfanas (sin pregunta ni regla que las concluya);
- ciclos entre hechos;
- reglas muertas (que no se pueden disparar nunca) y reglas con premisas o conclusión incompatibles;
- acciones declaradas sin regla o conclusiones de acción sin descripción;
- pares de hechos incompatibles mal formados, duplicados o desconocidos.

La orden devuelve un resumen y código de salida distinto de cero si hay
errores.

### Pasar los casos de prueba

```bash
python3 cli.py probar
```

Ejecuta todos los casos de `conocimiento/casos.yaml` usando sus respuestas en
lugar de preguntar. Para cada caso comprueba:

Cada caso se pasa **dos veces**, hacia delante y hacia atrás, y las dos deben
cumplirlo. Hacia atrás solo se exige que salgan las *acciones* de `espera`,
porque ese encadenamiento solo demuestra lo que necesita para llegar a una
acción (no calcula hechos intermedios que no hacen falta). Se comprueba:

- que aparecen todas las conclusiones de `espera`;
- que no aparece ninguna de `no_espera`.

Al final indica cuántos casos pasan y cuáles fallan, con el detalle de las
conclusiones que faltan o sobran. Devuelve código distinto de cero si hay
fallos.

### Simular el control difuso

```bash
python3 cli.py simular
```

Ejecuta la simulación del riego (14 días por defecto) con el controlador difuso y
con dos de referencia (on-off por umbrales y temporizador fijo), los compara y
guarda gráficas y métricas en `resultados/`.
Entre las métricas está el número de horas con el suelo encharcado y
temperaturas entre 10 y 17 °C, las condiciones que el dosier relaciona con el
mildiu (fila E9).

## Estructura del repositorio

```text
.
├── conocimiento/
│   ├── reglas.yaml          # preguntas, incompatibles, acciones y reglas
│   └── casos.yaml           # 24 casos de prueba sacados del dosier
├── asistente/
│   ├── __init__.py
│   ├── motor.py             # encadenamientos y estrategias
│   ├── explicacion.py       # por qué / cómo
│   ├── validador.py         # reglas muertas, ciclos e incompatibles
│   ├── difuso.py            # controlador difuso
│   ├── simulacion.py        # modelo del sistema y métricas
│   └── graficas.py          # gráficas de la simulación
├── cli.py                   # única puerta de entrada
├── requirements.txt
├── README.md
└── .gitignore
```

## Base de conocimiento

`conocimiento/reglas.yaml` contiene:

- **30 preguntas** para los hechos que se preguntan al usuario.
- **3 pares de hechos incompatibles** (incluye galerías con y sin zonas
  blanquecinas, que son descripciones excluyentes).
- **16 descripciones de acciones**, para no meter el texto de las medidas en el
  código.
- **32 reglas**:
  - 11 reglas de diagnóstico (S1-S13, sin S6 ni S10);
  - 3 reglas que generan hechos intermedios (D1-D3);
  - 18 reglas de medida (E1-E12).

Las reglas siguen dos pasos:

1. **Síntomas → plaga o enfermedad.** Por ejemplo, manchas plateadas → trips.
2. **Plaga + momento o umbral → medida.** Por ejemplo, mildiu + 10-17 °C +
   humedad alta → intervenir.

## Decisiones del grupo

El dosier no resuelve todos los casos. Estas son las decisiones tomadas y el
motivo:

| Decisión | Filas del dosier | Motivo |
|---|---|---|
| Limitar el sistema a **lechuga**. | S6, S10, E3, E4, E13 | El dosier recomienda un solo cultivo. Se excluyen la cásida (acelga/remolacha), el mildiu de la espinaca, los pulgones y los virus (sin síntomas descritos) y los gusanos del suelo (sin síntomas en la tabla S). |
| Distinguir minadora de mosca de la remolacha con dos hechos nuevos. | S3, S4 | Las dos producen galerías. Se pregunta si hay zonas blanquecinas o larvas al trasluz: si las hay, mosca de la remolacha; si no, minadora. |
| Distinguir mildiu, cercospora y bacteria con hechos específicos. | S9, S11, S12 | Las tres producen manchas. Se usan la masa blanca en el envés, el halo rojizo y las manchas necrosadas con lesión en el nervio central. |
| Distinguir podredumbre gris y blanca. | S7, S8 | La capa gris apunta a Botrytis; el moho blanco con puntos negros, a Sclerotinia. |
| Concretar el umbral de trips. | E1 | Antes del acogollado se usa 1-3 trips por planta; después, 10-25. Los umbrales son acumulativos: si se cumple el alto, una regla (D1) infiere el bajo. |
| Condicionar la intervención contra trips al riesgo de depreciar la cosecha. | E1 | El dosier indica que, sin virus TSWV, solo se interviene si hay riesgo de depreciar la cosecha. Se modela como premisa `riesgo_depreciar_cosecha`. |
| Recomendar trampas azules solo en invernadero. | E1 | El dosier sitúa las trampas azules en invernadero; se añade la premisa `en_invernadero` para no recomendarlas al aire libre. |
| Unificar depredadores y parasitoides en una sola acción de fauna auxiliar. | E3, E5 | Ambos son fauna auxiliar beneficiosa. Una única acción `accion_conservar_fauna_auxiliar` evita duplicar medidas con el mismo efecto. |
| Concretar «ataques importantes» de minadora. | E5 | Se interpreta como más del 20 % de las plantas con galerías. Es una decisión del grupo, no un número del dosier. |
| Concretar el momento de intervención contra orugas. | E2 | No hay umbral: se interviene solo si la mayoría de las larvas están en primeros estadios. |
| Decidir qué hacer con plagas sin umbral. | E8, E12 | Podredumbre blanca y nematodo no tienen umbral definido. Al diagnosticarlas se recomiendan medidas preventivas y retirada de restos, sin prescribir productos químicos. |
| Asimilar la mosca de la remolacha a las medidas de minadora. | S4, E5 | El dosier solo tiene una fila de medida para minadores. Se documenta esta simplificación. |
| Anticipar la intervención contra bacteria marginal. | E11 | Se aplican medidas preventivas desde el primer síntoma y se anticipa la intervención si hay historial y humedad alta. No se exige el rango 10-17 °C: el dosier solo atribuye ese rango al mildiu (E9), no a la bacteria. |
| No recomendar fitosanitarios. | — | Elegir un producto fitosanitario corresponde a un usuario profesional. El sistema solo recomienda medidas no químicas o consultar a un técnico. |
| Mostrar todas las acciones cuando hay varias plagas. | — | Una planta puede tener trips y mildiu a la vez. El encadenamiento hacia delante no se queda con la primera conclusión. |
| No incluir el hecho `cultivo` en las reglas. | — | Al ser un sistema solo de lechuga, no hace falta distinguir cultivos. La incompatibilidad `cultivo_lechuga`/`cultivo_espinaca` del dosier queda fuera por la misma razón. |
| Usar tres niveles de prioridad: 10 para diagnósticos e intervenciones, 5 para medidas preventivas y hechos intermedios de grupo (D2-D3) y 1 para el hecho intermedio de umbral (D1). | — | Simplifica el orden de la estrategia de prioridad y deja la estrategia de especificidad como alternativa. |
| Definir funciones difusas y reglas de riego concretas. | — | El dosier solo propone variables/etiquetas/rangos. Se usan trapezoidales/triangulares y reglas Mamdani conservadoras (no regar con suelo húmedo/encharcado; con suelo seco aumentar riego según temperatura). |
| Hacer que la salida difusa `nada` sea un singleton en 0 min. | — | Con un trapecio con soporte a la derecha, el centroide de "nada" quedaba en ~1 min aun con activación plena, por lo que el controlador regaba algo incluso con suelo húmedo/encharcado (contradiciendo las reglas). Al definir `nada` como 0 exacto, la desborrosificación respeta la decisión de no regar y la comparación con el on-off queda defendible. |
| Usar dos controladores de referencia: on-off y temporizador fijo. | — | El on-off reacciona a la humedad (20 min si <35 %, 8 min si <55 %, 0 si no); el temporizador es lo que haría un jardín real (10 min cada día). Así se ve qué aporta el difuso frente a uno simple y frente a no reaccionar a la lluvia. |
| Definir "encharcado" como humedad >= 80% en la simulación. | — | Hace operativa la métrica pedida (horas encharcado con 10–17 °C) y coincide con el inicio del conjunto difuso `encharcado`. |
| Modelar la humedad con dinámica horaria simple y decisión diaria. | — | No hay modelo físico en el dosier; se usa un balance didáctico (riego + lluvia − evapotranspiración por temperatura − consumo de las plantas − drenaje sobre el 80 %). El riego se decide una vez al día a las 7:00 porque el enunciado habla de «minutos de riego al día». Clima fresco con lluvia ocasional para que la franja 10-17 °C del mildiu aparezca. Semilla fija para reproducir resultados. |

### Cómo se leen los casos

En `casos.yaml`, lo que no aparece en `respuestas` se interpreta como `no`. Los
valores `"si"` y `"no"` se escriben entre comillas para que YAML no los
convierta en booleanos.

- `espera`: conclusiones que deben aparecer.
- `no_espera`: conclusiones que no deben aparecer.

Los 24 casos incluyen situaciones normales, casos límite (S3/S4, S9/S11),
varias plagas a la vez, un caso sin ninguna acción y casos negativos que
comprueban que no se interviene sin `riesgo_depreciar_cosecha` (C23) ni se
recomiendan trampas azules fuera del invernadero (C24).

## Detalles de implementación

- **Motor (`asistente/motor.py`):** dos encadenamientos sobre las mismas reglas.
  *Hacia delante* (`encadenar_adelante`, lo usa `probar`): dispara reglas hasta
  que no queda ninguna aplicable; si hay varias a la vez, la estrategia elige.
  *Hacia atrás* (`Consulta`, lo usa `diagnosticar`): intenta demostrar cada
  acción; baja a sus premisas y solo pregunta al usuario por los hechos que le
  faltan, parando en cuanto una premisa falla. Un hecho ya sabido no se vuelve
  a preguntar y, si un hecho es cierto, sus incompatibles pasan a falsos sin
  preguntar. Con una lechuga sana hace 11 preguntas de 30.
- **Explicación (`asistente/explicacion.py`):** `porque` muestra las reglas que
  necesitan el hecho y su objetivo; `como` reconstruye el árbol de reglas hasta las respuestas del usuario.
- **Validador (`asistente/validador.py`):** revisa ids duplicados, premisas
  huérfanas, ciclos, incompatibles mal definidos y reglas muertas (calcula qué
  hechos pueden llegar a ser ciertos y marca las reglas que no entran). Devuelve
  código != 0 si hay errores.
- **Control difuso (`asistente/difuso.py`):** Mamdani con fuzzificación por
  funciones trapezoidales/triangulares y desfuzzificación por centroide
  discreto (paso 0.1 min). Reglas (humedad x temperatura -> riego): seca/fría
  -> poco; seca/templada -> medio; seca/calurosa -> mucho; húmeda/fría -> nada;
  húmeda/templada -> nada; húmeda/calurosa -> poco; encharcada/* -> nada.
- **Simulación (`asistente/simulacion.py`):** modelo de la humedad del suelo con
  paso de una hora. El controlador decide **una vez al día** (a las 7:00) los
  minutos de riego, a partir de la humedad en ese momento y la temperatura media
  del día. El clima (temperatura y lluvia) se genera una vez con semilla fija y
  es el mismo para todos los controladores. Se compara el difuso con un on-off
  por umbrales (20 min si <35 %, 8 min si <55 %) y con un temporizador fijo
  (10 min diarios, llueva o no).
- **Métrica de mildiu:** se reportan horas con suelo encharcado (`humedad >= 80%`)
  y temperatura entre 10 y 17 °C, condición de riesgo asociada a E9 en el dosier.

## Cómo ampliar el sistema

Para añadir una regla:

1. Añadir la pregunta en `preguntas` si la premisa es nueva.
2. Añadir la regla en `reglas` con un `id` único, `si`, `entonces` y
   `prioridad`.
3. Añadir una acción en `acciones` si la conclusión es una medida nueva.
4. Ejecutar `python3 cli.py validar`.
5. Añadir o ajustar un caso en `casos.yaml` y ejecutar
   `python3 cli.py probar`.

Para cambiar un umbral, se modifica el YAML, no el código.

## Control difuso

La parte de control decide los **minutos de riego al día**:

| Variable | Tipo | Rango propuesto | Etiquetas |
|---|---|---|---|
| Humedad del suelo | Entrada | 0-100 % | seco, húmedo, encharcado |
| Temperatura del aire | Entrada | 0-40 °C | fría, templada, calurosa |
| Tiempo de riego | Salida | 0-30 min | nada, poco, medio, mucho |

Los rangos son una propuesta del dosier para empezar, no valores de la guía.
La simulación compara el controlador difuso con otros dos y mide, entre otras
cosas, las horas de encharcamiento con 10-17 °C (`python3 cli.py simular`).

## Limitaciones actuales

- Los rangos y funciones del control difuso son una propuesta didáctica, no
  valores calibrados de campo.
- El modelo de suelo es simplificado (no considera tipo de suelo, drenaje real,
  radiación, viento ni estado fenológico).
- La etiqueta de salida `nada` es un singleton en 0 min: solo domina la salida cuando
  es la única regla activa; si se mezcla con otras, pesa poco en el centroide.
- El sistema no sustituye a un técnico ni elige productos fitosanitarios.

## Referencias

- **Dosier de reglas · Huerto**, basado en la Guía de gestión integrada de
  plagas de hortícolas de hoja del Ministerio de Agricultura.
- Enunciado del proyecto final de Sistemas Expertos y Control Difuso.
