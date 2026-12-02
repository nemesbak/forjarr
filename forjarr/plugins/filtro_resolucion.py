PLUGIN = {
    "id": "filtro_resolucion", "tipo": "filtro",
    "nombre": {"es": "Resolución", "en": "Resolution"},
    "desc": {"es": "Solo convierte vídeos dentro de un rango de altura (p. ej. solo 1080p: 900-1200).",
             "en": "Only converts videos within a height range (e.g. 1080p only: 900-1200)."},
    "opciones": [
        {"k": "min", "tipo": "numero", "def": 900, "label": {"es": "Altura mínima (px)", "en": "Minimum height (px)"}},
        {"k": "max", "tipo": "numero", "def": 1200, "label": {"es": "Altura máxima (px, 0 = sin límite)", "en": "Maximum height (px, 0 = no limit)"}},
    ],
}


def filtro(ruta, info, opts):
    h = info.get("height") or 0
    if opts.get("min") and h < float(opts["min"]):
        return f"resolución {h}p < {opts['min']}p"
    if opts.get("max") and h > float(opts["max"]):
        return f"resolución {h}p > {opts['max']}p"
    return None
