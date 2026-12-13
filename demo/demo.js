/* Forjarr — demostración sin servidor.
   Va antes de app.js: contesta a /api/* con los datos de ejemplo de datos.json (generados por demo/generar.py con el
   código real del servidor). Se puede mirar y tocar todo; lo que se guarda solo dura hasta recargar la página. */
(function () {
  const fetchReal = window.fetch.bind(window);
  let D = null;
  const cargar = () => D ? Promise.resolve(D) : fetchReal("datos.json").then(r => r.json()).then(d => {
    // las fechas de ejemplo se mueven a «ahora», para que el panel parezca de hoy
    const delta = Date.now() / 1000 - d.capturado;
    const mover = s => s.replace(/\b(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\b/g, f => {
      const t = new Date(new Date(f.replace(" ", "T")).getTime() + delta * 1000), p = n => String(n).padStart(2, "0");
      return `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())} ${p(t.getHours())}:${p(t.getMinutes())}:${p(t.getSeconds())}`;
    });
    D = JSON.parse(mover(JSON.stringify(d)));
    D.estado.dias.forEach(x => { x.dia = mover(x.dia + " 12:00:00").slice(0, 10); });
    D.estado.trabajos.forEach(x => { x.desde += delta; x.t += delta; });
    return D;
  });
  const json = (v, code = 200) => new Response(JSON.stringify(v), {status: code, headers: {"Content-Type": "application/json"}});
  const TERMINA = ["hecho", "saltado", "error", "ignorado", "terminados"];
  const EN_MARCHA = ["en_curso", "equipo", "troceando", "cambiando", "probando"];

  function cola(q) {
    const est = q.get("estado") || "pendiente", txt = (q.get("q") || "").toLowerCase(), dia = q.get("dia"), bib = q.get("biblioteca");
    let f = D.archivos.filter(a => est === "todos" ? true : est === "terminados" ? ["hecho", "saltado", "error"].includes(a.estado)
      : est === "en_curso" ? EN_MARCHA.includes(a.estado) : a.estado === est);
    if (txt) f = f.filter(a => a.ruta.toLowerCase().includes(txt));
    if (dia) f = f.filter(a => (a.fecha || "").startsWith(dia));
    if (bib) f = f.filter(a => String(a.biblioteca) === bib);
    f.sort(TERMINA.includes(est) ? (a, b) => (b.fecha || "").localeCompare(a.fecha || "") : (a, b) => b.size - a.size);
    const n = Math.max(1, Math.min(100, +(q.get("n") || 100))), pag = +(q.get("pag") || 0);
    return {total: f.length, filas: f.slice(pag * 100, pag * 100 + n)};
  }

  function explorar(q) {
    const ruta = q.get("ruta") || "/";
    const dirs = new Set(), vids = [];
    D.archivos.forEach(a => {
      if (!a.ruta.startsWith(ruta === "/" ? "/" : ruta + "/")) return;
      const resto = a.ruta.slice(ruta === "/" ? 1 : ruta.length + 1).split("/");
      if (resto.length > 1) dirs.add(resto[0]); else vids.push(resto[0]);
    });
    return {ruta, padre: ruta === "/" ? "/" : ruta.replace(/\/[^/]*$/, "") || "/", dirs: [...dirs].sort(),
      ...(q.get("archivos") ? {archivos: vids.sort()} : {})};
  }

  async function responder(url, op) {
    await cargar();
    const u = new URL(url, location.href), p = u.pathname.replace(/^.*?\/api\//, "/api/"), q = u.searchParams;
    const post = op && op.method && op.method !== "GET";
    let cuerpo = {};
    try { cuerpo = post && op.body ? JSON.parse(op.body) : {}; } catch (e) {}
    if (post) {
      if (p === "/api/ajustes") Object.assign(D.ajustes, cuerpo);
      if (p === "/api/pausa") D.estado.pausa = !D.estado.pausa;
      if (p === "/api/perfiles/probar") return json({error: "demo"});
      const m = p.match(/^\/api\/nodos\/([^/]+)$/);
      if (m) { const n = D.nodos.find(x => x.id === m[1]); if (n && cuerpo.cfg) Object.assign(n.cfg, cuerpo.cfg); }
      return json({ok: true, demo: true});
    }
    const directo = {"/api/sesion": "sesion", "/api/estado": "estado", "/api/bibliotecas": "bibliotecas", "/api/perfiles": "perfiles",
      "/api/nodos": "nodos", "/api/modulos": "modulos", "/api/pasos": "pasos", "/api/plugins": "plugins", "/api/ajustes": "ajustes",
      "/api/sueltos": "sueltos"};
    if (directo[p]) return json(p === "/api/estado" ? {...D.estado, pausa: D.estado.pausa, nodos: D.nodos} : D[directo[p]]);
    if (p === "/api/cola") return json(cola(q));
    if (p === "/api/explorar") return json(explorar(q));
    if (p === "/api/archivo") return json(D.archivos.find(a => String(a.id) === q.get("id")) || {});
    if (p === "/api/resumen") return json({lineas: []});
    const m = p.match(/^\/api\/bibliotecas\/(\d+)\/estadisticas$/);
    if (m) return json(D.estadisticas[m[1]] || {});
    return json({error: "no"}, 404);
  }

  window.fetch = (url, op) => {
    const s = String(url);
    if (/(^|\/)api\//.test(s)) return responder(s, op);
    if (s.startsWith("/i18n/")) return fetchReal(s.slice(1), op);     // en GitHub Pages la web vive en una subcarpeta
    return fetchReal(url, op);
  };
  if (navigator.serviceWorker) navigator.serviceWorker.register = () => Promise.resolve();   // la demo no se instala
  window.EventSource = undefined;          // sin directo: app.js pregunta cada 3 s, y le contesta esto mismo
  // aviso fijo de que es una demostración
  addEventListener("DOMContentLoaded", () => {
    const es = (localStorage.forjarrLang || navigator.language || "").startsWith("es");
    const b = document.createElement("div");
    b.style.cssText = "position:fixed;left:50%;top:6px;transform:translateX(-50%);z-index:9999;background:#e8590c;color:#fff;" +
      "padding:6px 14px;border-radius:999px;font:600 13px system-ui;box-shadow:0 2px 10px #0006";
    b.innerHTML = es ? 'Demostración con datos de ejemplo · nada se guarda · <a style="color:#fff" href="https://github.com/nemesbak/forjarr">Instalar Forjarr</a>'
      : 'Demo with sample data · nothing is saved · <a style="color:#fff" href="https://github.com/nemesbak/forjarr">Install Forjarr</a>';
    document.body.appendChild(b);
  });
})();
