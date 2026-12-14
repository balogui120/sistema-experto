# AGENTS.md

Course project (Sistemas Expertos y Control Difuso) for a lettuce-garden expert
system plus a fuzzy irrigation controller. Code, comments, YAML and docs are in
Spanish; keep it that way.

## Critical constraints

- **Knowledge lives only in YAML.** `asistente/motor.py` and the rest of the code
  must not contain symptoms, thresholds, diagnoses or action text. All domain
  knowledge goes in `conocimiento/`.
- **`cli.py` is the only entrypoint.** The four commands are `diagnosticar`,
  `simular`, `validar`, `probar`. Do not add alternative scripts for the same tasks.
- **Do not invent domain knowledge** beyond `Dosier de reglas · Huerto.pdf`.
  Where the dossier is silent, make a decision and record it in the README
  `## Decisiones del grupo` table (the grading rubric requires this).
- **Edit the canonical files** `conocimiento/reglas.yaml` and
  `conocimiento/casos.yaml`. Do not create parallel copies (e.g. `*_huerto.yaml`);
  that caused lost edits before.

## Current state (verify before assuming)

- Every module under `asistente/` (`motor`, `explicacion`, `validador`, `difuso`,
  `simulacion`, `graficas`) is a docstring + `TODO` stub.
- `cli.py` parses arguments but prints "todavía no está implementada" for every
  command.
- There is no `pyproject.toml`, no pytest/lint/typecheck config, and no test
  suite. Do not assume `pytest`, `ruff`, `mypy`, etc. exist.
- `python3 cli.py probar` is the *intended* test runner (reads
  `conocimiento/casos.yaml`), but it is not implemented yet.

## Knowledge base format (`conocimiento/reglas.yaml`)

- Top-level keys: `preguntas`, `incompatibles`, `acciones`, `reglas`.
- A rule is `{id, si, entonces, prioridad}`.
- Priorities are three levels: `10` diagnosis/intervention, `5` preventive and
  intermediate group facts (D2/D3), `1` intermediate threshold fact (D1).
- D1 makes trips thresholds cumulative: reaching 10–25 implies reaching 1–3.
- **Every `accion_*` conclusion must have a text entry in `acciones:`**, or the
  explanation/output has no description.
- **Every premise must have a `preguntas` entry or be concluded by some rule**
  (the validator is required to flag orphan premises, cycles and dead rules).
- `incompatibles` are pairs that cannot be true together; keep them logically
  consistent (e.g. galleries with vs. without whitish zones are exclusive).

## Test cases (`conocimiento/casos.yaml`)

- Each case: `id`, `descripcion`, `respuestas`, `espera`, optional `no_espera`.
- **Any fact not listed in `respuestas` is treated as `no`** when running cases.
- Quote `"si"` / `"no"` values so YAML does not convert them to booleans.
- Keep `espera`/`no_espera` facts/actions in sync with the rules; use the YAML
  keys exactly as spelled in `reglas.yaml`.

## Commands

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # PyYAML, numpy, matplotlib
python3 cli.py --help                    # works
python3 cli.py diagnosticar|simular|validar|probar   # stubs for now
```

Quick structural sanity check after editing the YAML:

```bash
python3 -c "import yaml; r=yaml.safe_load(open('conocimiento/reglas.yaml')); c=yaml.safe_load(open('conocimiento/casos.yaml')); print(len(r['reglas']), len(c['casos']))"
```

## Notes

- The directory is `conocimiento` (singular).
- Simulation artifacts go to `resultados/` and `*.png`; both are gitignored.
- README documents install/use, the required deliverable checklist, and the
  modeling decisions. Update it whenever rules/cases change in a way a reader
  would not expect.
