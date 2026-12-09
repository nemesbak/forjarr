# Contributing / Colaborar

Thanks for helping! / ¡Gracias por ayudar!

1. Open an issue first for anything bigger than a small fix, so we agree on the approach.
2. Keep it to the standard library and ffmpeg: no new Python dependencies.
3. Visible text goes through `t("key")` with the key in both `forjarr/i18n/es.json` and `en.json`.
4. A bug fix comes with a test in `tests/` that failed before the fix.
5. Run `python comprobar.py` (lint, tests, compile, web syntax). CI runs the same and won't publish the image if it fails.

`CLAUDE.md` explains where each thing lives (queue state, quality rules, ffmpeg options, profile steps).

---

1. Para algo más que un arreglo pequeño, abre antes un issue y lo hablamos.
2. Solo biblioteca estándar y ffmpeg: sin dependencias nuevas.
3. Los textos visibles van con `t("clave")` y la clave en `es.json` y `en.json`.
4. Un arreglo de un fallo lleva su prueba en `tests/` que fallaba antes.
5. Pasa `python comprobar.py` antes de enviar.
