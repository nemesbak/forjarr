# Contributing / Colaborar

Thanks for helping! / ¡Gracias por ayudar!

1. Open an issue first for anything bigger than a small fix, so we agree on the approach.
2. Keep it to the standard library and ffmpeg: no new Python dependencies.
3. Visible text goes through `t("key")` with the key in both `forjarr/i18n/es.json` and `en.json`.
4. A bug fix comes with a test in `tests/` that failed before the fix.
5. Run `python comprobar.py` (lint, tests, compile, web syntax). CI runs the same and won't publish the image if it fails.

6. Note user-visible changes in `CHANGELOG.md`.

**Run it on your machine** (no Docker needed, just Python 3.12 and ffmpeg in the PATH):

    FORJARR_CONFIG=./dev-config python -m forjarr server      # panel at http://localhost:8108
    python demo/generar.py _site && python -m http.server -d _site   # the demo, with sample data

Everything happens on `main` (pull requests go there). The `latest` image is only updated when a version is released; every push to `main` builds the `develop` image.

Good first issues are labelled [`good first issue`](https://github.com/nemesbak/forjarr/labels/good%20first%20issue).
Questions go to [Discussions](https://github.com/nemesbak/forjarr/discussions); security problems, see `SECURITY.md`.

`CLAUDE.md` explains where each thing lives (queue state, quality rules, ffmpeg options, profile steps).

---

1. Para algo más que un arreglo pequeño, abre antes un issue y lo hablamos.
2. Solo biblioteca estándar y ffmpeg: sin dependencias nuevas.
3. Los textos visibles van con `t("clave")` y la clave en `es.json` y `en.json`.
4. Un arreglo de un fallo lleva su prueba en `tests/` que fallaba antes.
5. Pasa `python comprobar.py` antes de enviar.
6. Apunta en `CHANGELOG.md` lo que note quien usa Forjarr.

Para probarlo en tu equipo: `FORJARR_CONFIG=./dev-config python -m forjarr server` (panel en http://localhost:8108).
