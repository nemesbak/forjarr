import urllib.parse
import urllib.request

PLUGIN = {
    "id": "telegram", "tipo": "aviso",
    "nombre": {"es": "Telegram", "en": "Telegram"},
    "desc": {"es": "Mensajes por Telegram: resumen diario y, si quieres, cada conversión o error.",
             "en": "Telegram messages: daily summary and, optionally, every conversion or error."},
    "opciones": [
        {"k": "token", "tipo": "clave", "def": "", "label": {"es": "Token del bot", "en": "Bot token"}},
        {"k": "chat", "tipo": "texto", "def": "", "label": {"es": "Chat ID", "en": "Chat ID"}},
        {"k": "hilo", "tipo": "texto", "def": "", "label": {"es": "Hilo (opcional)", "en": "Topic/thread (optional)"}},
        {"k": "eventos", "tipo": "lista", "def": "resumen, error, nodo",
         "label": {"es": "Eventos (hecho, saltado, error, nodo, resumen)", "en": "Events (hecho, saltado, error, nodo, resumen)"}},
    ],
}


def aviso(evento, texto, datos, opts):
    if not opts.get("token") or not opts.get("chat"):
        return
    if evento not in [x.strip() for x in str(opts.get("eventos") or "").split(",")]:
        return
    d = {"chat_id": opts["chat"], "text": texto, "parse_mode": "HTML", "disable_web_page_preview": "true"}
    if opts.get("hilo"):
        d["message_thread_id"] = opts["hilo"]
    urllib.request.urlopen(f"https://api.telegram.org/bot{opts['token']}/sendMessage",
                           data=urllib.parse.urlencode(d).encode(), timeout=20).read()
