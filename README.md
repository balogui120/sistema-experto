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
| Motor de inferencia y explicaciones | Pendiente |
| Validador de la base | Pendiente |
| Controlador difuso, simulación y gráficas | Pendiente |
| Órdenes del CLI | Esqueleto creado; lógica pendiente |

Las cuatro órdenes ya existen en `cli.py`, pero de momento responden que su
lógica está pendiente de implementar. La base de conocimiento y los casos ya
están escritos y comprobados.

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
python3 cli.py diagnosticar
```

El programa hará preguntas de sí o no sobre lo que se ve en la planta. El
usuario puede responder `si` o `no`. Durante las preguntas se podrá pedir una
explicación y al final se podrá pedir el razonamiento completo:

- `porque`: explica por qué se está preguntando ese hecho y qué regla lo
  necesita.
- `como`: explica cómo se ha llegado a las conclusiones, nombrando las reglas
  utilizadas.
- `salir`: termina el diagnóstico.

La estrategia se elegirá al ejecutar, con la opción prevista
`--estrategia prioridad` o `--estrategia especificidad`:

- **Prioridad:** atiende primero las reglas con mayor `prioridad`.
- **Especificidad:** atiende primero las reglas con más premisas.

Mientras el motor no esté implementado, el CLI solo muestra el esqueleto de las
órdenes.

El diagnóstico mostrará todas las plagas y acciones aplicables, no solo la
primera. Esto es importante porque una planta puede tener trips y mildiu a la
vez.

### Validar la base

```bash
python3 cli.py validar
```

Comprobará:

- reglas que nunca se pueden disparar;
- ciclos entre hechos;
- premisas sin pregunta y sin regla que las concluya;
- pares de hechos incompatibles.

La orden devolverá un resumen y un código de salida distinto de cero si hay
errores.

### Pasar los casos de prueba

```bash
python3 cli.py probar
```

Ejecuta todos los casos de `conocimiento/casos.yaml` usando sus respuestas en
lugar de preguntar. Para cada caso comprueba:

- que aparecen todas las conclusiones de `espera`;
- que no aparece ninguna de `no_espera`.

Al final indica cuántos casos pasan y cuáles fallan, con el detalle de las
conclusiones que faltan o sobran.

### Simular el control difuso

```bash
python3 cli.py simular
```

Ejecutará la simulación del riego con el controlador difuso y con un
controlador de referencia, comparará ambos y guardará las gráficas y las
métricas en `resultados/`. Entre las métricas estará el número de horas con el
suelo encharcado y temperaturas entre 10 y 17 °C, las condiciones que el
dosier relaciona con el mildiu (fila E9).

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
La simulación comparará el controlador difuso con al menos otro controlador y
medirá, entre otras cosas, las horas de encharcamiento con 10-17 °C.

## Limitaciones actuales

- El motor, el validador, el controlador difuso y las gráficas todavía no
  están implementados.
- Los rangos del control difuso son una propuesta inicial.
- El sistema no sustituye a un técnico ni elige productos fitosanitarios.

## Referencias

- **Dosier de reglas · Huerto**, basado en la Guía de gestión integrada de
  plagas de hortícolas de hoja del Ministerio de Agricultura.
- Enunciado del proyecto final de Sistemas Expertos y Control Difuso.
