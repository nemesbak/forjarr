import re

from forjarr.plugins._http import pedir

PLUGIN = {
    "id": "discord", "tipo": "aviso",
    "nombre": {"es": "Discord", "en": "Discord"},
    "desc": {"es": "Mensajes a un canal de Discord mediante webhook.", "en": "Messages to a Discord channel via webhook."},
    "opciones": [
        {"k": "webhook", "tipo": "clave", "def": "", "label": {"es": "URL del webhook", "en": "Webhook URL"}},
        {"k": "eventos", "tipo": "lista", "def": "resumen, error, nodo",
         "label": {"es": "Eventos (hecho, saltado, error, nodo, resumen)", "en": "Events (hecho, saltado, error, nodo, resumen)"}},
    ],
}


def aviso(evento, texto, datos, opts):
    if not opts.get("webhook") or evento not in [x.strip() for x in str(opts.get("eventos") or "").split(",")]:
        return
    texto = re.sub(r"</?b>", "**", texto)
    pedir(opts["webhook"], "POST", {"username": "Forjarr", "content": re.sub(r"<[^>]+>", "", texto)[:1900]},
          cabeceras={"User-Agent": "Forjarr"})
