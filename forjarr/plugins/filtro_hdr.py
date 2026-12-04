PLUGIN = {
    "id": "filtro_hdr", "tipo": "filtro", "solo_recodificar": True,
    "nombre": {"es": "HDR y Dolby Vision", "en": "HDR and Dolby Vision"},
    "desc": {"es": "Dolby Vision se pierde al recodificar: por defecto esos archivos no se tocan. El HDR10 sí se conserva.",
             "en": "Dolby Vision is lost when re-encoding: by default those files are left alone. HDR10 is preserved."},
    "opciones": [
        {"k": "saltar_dv", "tipo": "bool", "def": True, "label": {"es": "Saltar Dolby Vision", "en": "Skip Dolby Vision"}},
        {"k": "saltar_hdr", "tipo": "bool", "def": False, "label": {"es": "Saltar también HDR10/HLG", "en": "Also skip HDR10/HLG"}},
    ],
}


def filtro(ruta, info, opts):
    if info.get("dv") and opts.get("saltar_dv", True):
        return "Dolby Vision"
    if info.get("hdr") and opts.get("saltar_hdr"):
        return "HDR"
    return None
