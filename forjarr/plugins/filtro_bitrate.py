PLUGIN = {
    "id": "filtro_bitrate", "tipo": "filtro", "solo_recodificar": True,
    "nombre": {"es": "Bitrate mínimo", "en": "Minimum bitrate"},
    "desc": {"es": "No toca archivos que ya van muy comprimidos: recodificarlos apenas ahorra y pierde calidad.",
             "en": "Skips files that are already heavily compressed: re-encoding them saves little and loses quality."},
    "opciones": [
        {"k": "kbps", "tipo": "numero", "def": 2500, "label": {"es": "Bitrate mínimo (kbps)", "en": "Minimum bitrate (kbps)"}},
        {"k": "mb", "tipo": "numero", "def": 0, "label": {"es": "Tamaño mínimo (MB, 0 = sin límite)", "en": "Minimum size (MB, 0 = no limit)"}},
    ],
}


def filtro(ruta, info, opts):
    if info.get("kbps") and info["kbps"] < float(opts.get("kbps") or 0):
        return f"bitrate bajo ({info['kbps']} kbps)"
    if opts.get("mb") and info.get("size", 0) < float(opts["mb"]) * 1e6:
        return f"pequeño ({info.get('size', 0) / 1e6:.0f} MB)"
    return None
