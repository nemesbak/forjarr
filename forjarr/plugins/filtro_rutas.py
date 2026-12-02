import re

PLUGIN = {
    "id": "filtro_rutas", "tipo": "filtro",
    "nombre": {"es": "Excluir carpetas", "en": "Exclude folders"},
    "desc": {"es": "Deja fuera rutas que contengan alguno de estos textos (p. ej. /anime/, sample). Admite expresiones regulares.",
             "en": "Leaves out paths containing any of these texts (e.g. /anime/, sample). Regular expressions allowed."},
    "opciones": [
        {"k": "excluir", "tipo": "lista", "def": "sample, /extras/, /featurettes/, /trailers/, /interviews/, /behind the scenes/, /deleted scenes/, /scenes/, /shorts/, /other/",
         "label": {"es": "Excluir (separado por comas)", "en": "Exclude (comma separated)"}},
        {"k": "solo", "tipo": "lista", "def": "", "label": {"es": "Solo estas (vacío = todas)", "en": "Only these (empty = all)"}},
    ],
}


def _lista(v):
    return [x.strip() for x in str(v or "").split(",") if x.strip()]


def filtro(ruta, info, opts):
    for p in _lista(opts.get("excluir")):
        if re.search(p, ruta, re.I):
            return f"excluido ({p})"
    solo = _lista(opts.get("solo"))
    if solo and not any(re.search(p, ruta, re.I) for p in solo):
        return "fuera de las carpetas elegidas"
    return None
