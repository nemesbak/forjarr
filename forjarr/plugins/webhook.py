from forjarr.plugins._http import pedir

PLUGIN = {
    "id": "webhook", "tipo": "aviso",
    "nombre": {"es": "Webhook genérico", "en": "Generic webhook"},
    "desc": {"es": "Manda cada evento como JSON (sirve para n8n, Home Assistant, ntfy…).",
             "en": "Posts every event as JSON (works with n8n, Home Assistant, ntfy…)."},
    "opciones": [
        {"k": "url", "tipo": "texto", "def": "", "label": {"es": "URL", "en": "URL"}},
        {"k": "eventos", "tipo": "lista", "def": "hecho, saltado, error, nodo, resumen", "label": {"es": "Eventos", "en": "Events"}},
    ],
}


def aviso(evento, texto, datos, opts):
    if opts.get("url") and evento in [x.strip() for x in str(opts.get("eventos") or "").split(",")]:
        pedir(opts["url"], "POST", {"evento": evento, "texto": texto, "datos": datos})
