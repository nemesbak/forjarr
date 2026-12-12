"""Pruebas de la cola: las transiciones de estado de archivos y trozos, contra una base SQLite temporal.

    python -m unittest discover -s tests
"""
import json
import os
import tempfile
import unittest

_tmp = tempfile.mkdtemp(prefix="forjarr-test-")
os.environ["FORJARR_CONFIG"] = _tmp

from forjarr import cola, db

ODIN = {"id": "odin", "nombre": "Odin"}
PC = {"id": "pc", "nombre": "PC"}


class BaseCola(unittest.TestCase):
    def setUp(self):
        db.preparar()
        c = db.db()
        c.execute("DELETE FROM archivos")
        c.execute("DELETE FROM trozos")
        cola._vivos.clear()
        self.dir = tempfile.mkdtemp(dir=_tmp)

    def archivo(self, estado="pendiente", ajustes=None, nombre="peli.mkv"):
        ruta = os.path.join(self.dir, nombre)
        open(ruta, "wb").close()
        c = db.db()
        c.execute("INSERT INTO archivos(biblioteca, ruta, size, dur, estado, ajustes) VALUES(1,?,?,?,?,?)",
                  (ruta, 1000, 3000, estado, json.dumps(ajustes) if ajustes else None))
        return c.execute("SELECT last_insert_rowid()").fetchone()[0], ruta

    def estado(self, fid):
        return db.db().execute("SELECT estado, nodo FROM archivos WHERE id=?", (fid,)).fetchone()


class TestTrabajo(unittest.TestCase):
    def test_id_de_trozo_ida_y_vuelta(self):
        j = cola.Trabajo(42, 3)
        self.assertEqual(cola.Trabajo.de_id(j.id).fid, 42)
        self.assertEqual(cola.Trabajo.de_id(j.id).k, 3)
        self.assertFalse(cola.Trabajo.de_id(42).es_trozo)

    def test_rutas(self):
        self.assertTrue(cola.Trabajo(7).salida("/m/peli.mkv").endswith(".forjarr-7.part"))
        self.assertTrue(cola.Trabajo(7, 0).entrada("/m/peli.mkv").replace("\\", "/").endswith(".forjarr-7.trozos/s000.mkv"))
        self.assertTrue(cola.Trabajo(7, 12).salida("/m/peli.mkv").replace("\\", "/").endswith(".forjarr-7.trozos/o012.mkv"))


class TestArchivo(BaseCola):
    def test_asignar_solo_una_vez(self):
        fid, ruta = self.archivo()
        self.assertTrue(cola.asignar(fid, ODIN, "nvenc", ruta, 1000))
        self.assertFalse(cola.asignar(fid, PC, "amf", ruta, 1000))
        self.assertEqual(tuple(self.estado(fid)), ("en_curso", "odin"))
        self.assertEqual([v["fid"] for v in cola.en_directo()], [fid])

    def test_marcar_saca_del_directo(self):
        fid, ruta = self.archivo()
        cola.asignar(fid, ODIN, "nvenc", ruta, 1000)
        cola.marcar(fid, "saltado", motivo="no compensa")
        self.assertEqual(self.estado(fid)["estado"], "saltado")
        self.assertEqual(cola.en_directo(), [])

    def test_latido_cancela_lo_que_ya_no_es_suyo(self):
        fid, ruta = self.archivo()
        cola.asignar(fid, ODIN, "nvenc", ruta, 1000)
        self.assertEqual(cola.progreso(PC, [{"fid": fid, "pct": 10}]), [fid])
        self.assertEqual(cola.progreso(ODIN, [{"fid": fid, "pct": 10}]), [])
        self.assertEqual(cola.vivo(fid)["pct"], 10)

    def test_recortar_mientras_convierte_cancela_al_nodo(self):
        # el editor deja aplicar un corte con el archivo en curso: la conversión era de la versión sin cortar
        fid, ruta = self.archivo()
        cola.asignar(fid, ODIN, "nvenc", ruta, 1000)
        cola.marcar(fid, "recortando")
        self.assertEqual(cola.progreso(ODIN, [{"fid": fid, "pct": 40}]), [fid])
        self.assertIsNone(cola.vivo(fid))

    def test_atascado_vuelve_a_la_cola(self):
        fid, ruta = self.archivo()
        cola.asignar(fid, ODIN, "nvenc", ruta, 1000)
        self.assertEqual(cola.progreso(ODIN, [{"fid": fid, "pct": 40, "fase": "convirtiendo"}]), [])
        cola._vivos[fid]["mov"] -= cola.ATASCO_SEG + 1                  # media hora sin moverse del 40 %
        self.assertEqual(cola.progreso(ODIN, [{"fid": fid, "pct": 40, "fase": "convirtiendo"}]), [fid])
        f = db.db().execute("SELECT estado, intentos, motivo FROM archivos WHERE id=?", (fid,)).fetchone()
        self.assertEqual((f["estado"], f["intentos"]), ("pendiente", 1))
        self.assertIn("atascado", f["motivo"])

    def test_atascado_siempre_acaba_en_error(self):
        fid, ruta = self.archivo()
        db.db().execute("UPDATE archivos SET intentos=1 WHERE id=?", (fid,))
        cola.asignar(fid, ODIN, "nvenc", ruta, 1000)
        cola.progreso(ODIN, [{"fid": fid, "pct": 40, "fase": "convirtiendo"}])
        cola._vivos[fid]["mov"] -= cola.ATASCO_SEG + 1
        cola.progreso(ODIN, [{"fid": fid, "pct": 40, "fase": "convirtiendo"}])
        f = db.db().execute("SELECT estado FROM archivos WHERE id=?", (fid,)).fetchone()
        self.assertEqual(f["estado"], "error")

    def test_medir_mucho_rato_no_es_atasco(self):
        """Una 4K pasa >30 min midiendo calidad con pct 0; al empezar a convertir no se debe cancelar."""
        fid, ruta = self.archivo()
        cola.asignar(fid, ODIN, "nvenc", ruta, 1000)
        cola.progreso(ODIN, [{"fid": fid, "pct": 0, "fase": "probando"}])
        cola._vivos[fid]["mov"] -= cola.ATASCO_SEG + 1
        cola._vivos[fid]["desde"] -= cola.ATASCO_SEG + 1
        self.assertEqual(cola.progreso(ODIN, [{"fid": fid, "pct": 0, "fase": "convirtiendo"}]), [])

    def test_no_atascado_si_avanza_o_mide(self):
        self.assertFalse(cola.atascado({"pct": 40, "mov": 0, "fase": "comprobando"}, 60, ahora=10 ** 6))
        self.assertFalse(cola.atascado({"pct": 40, "mov": 0, "pausado": True, "fase": "convirtiendo"}, 60, ahora=10 ** 6))
        self.assertTrue(cola.atascado({"pct": 40, "mov": 0, "fase": "convirtiendo"}, 60, ahora=10 ** 6))

    def test_latido_devuelve_lo_olvidado(self):
        fid, ruta = self.archivo()
        cola.asignar(fid, ODIN, "nvenc", ruta, 1000)
        db.db().execute("UPDATE archivos SET inicio='2000-01-01 00:00:00' WHERE id=?", (fid,))
        cola.progreso(ODIN, [])
        self.assertEqual(tuple(self.estado(fid)), ("pendiente", None))

    def test_nodo_caido_devuelve_todo(self):
        fid, ruta = self.archivo()
        cola.asignar(fid, ODIN, "nvenc", ruta, 1000)
        self.assertEqual(cola.devolver_del_nodo("odin"), [ruta])
        self.assertEqual(self.estado(fid)["estado"], "pendiente")


class TestEquipo(BaseCola):
    def repartido(self, n=3):
        fid, ruta = self.archivo(estado="en_curso")
        cola.a_trocear(fid)
        cola.en_equipo(fid, {"codec": "hevc"}, "cpu", "hevc", [600.0] * n)
        return fid, ruta

    def puede(self, motor, codec):
        return motor == "cpu"

    def test_trozos_y_union(self):
        fid, ruta = self.repartido(2)
        self.assertEqual(self.estado(fid)["estado"], "equipo")
        t1 = cola.asignar_trozo(ODIN, {"cpu": 1}, self.puede)
        t2 = cola.asignar_trozo(PC, {"cpu": 1}, self.puede)
        self.assertIsNone(cola.asignar_trozo(PC, {"cpu": 1}, self.puede))
        for t, nodo in ((t1, ODIN), (t2, PC)):
            os.makedirs(os.path.dirname(t["parte"]), exist_ok=True)
            with open(t["parte"], "wb") as f:
                f.write(b"x")
            self.assertEqual(cola.trozo_terminado(nodo, t["fid"], "trozo_ok"), "ok")
        self.assertEqual(self.estado(fid)["estado"], "pendiente")
        f = db.db().execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
        j = cola.asignar_union(f, ODIN)
        self.assertEqual(j["unir"]["n"], 2)
        self.assertEqual(self.estado(fid)["estado"], "en_curso")

    def test_motor_distinto_no_coge_trozos(self):
        self.repartido(2)
        self.assertIsNone(cola.asignar_trozo(PC, {"gpu": 1, "cpu": 0}, lambda m, c: m == "amf"))

    def test_entrega_vacia_vuelve_a_la_cola(self):
        fid, _ = self.repartido(2)
        t = cola.asignar_trozo(ODIN, {"cpu": 1}, self.puede)
        self.assertEqual(cola.trozo_terminado(ODIN, t["fid"], "trozo_ok"), "incompleto")
        self.assertIsNotNone(cola.asignar_trozo(PC, {"cpu": 1}, self.puede))

    def test_dos_fallos_lo_hacen_entero(self):
        fid, ruta = self.repartido(2)
        for nodo in (ODIN, PC):
            t = cola.asignar_trozo(nodo, {"cpu": 1}, self.puede)
            r = cola.trozo_terminado(nodo, t["fid"], "fallo")
        self.assertEqual(r, "fracaso")
        f = db.db().execute("SELECT estado, ajustes FROM archivos WHERE id=?", (fid,)).fetchone()
        self.assertEqual(f["estado"], "pendiente")
        self.assertTrue(json.loads(f["ajustes"])["sin_equipo"])
        self.assertFalse(os.path.exists(cola.carpeta_trozos(ruta, fid)))
        self.assertEqual(db.db().execute("SELECT COUNT(*) FROM trozos").fetchone()[0], 0)

    def test_carpeta_recreada_tras_limpiar_se_barre(self):
        # un nodo por SMB vuelve a crear la carpeta vacía justo tras limpiar: antes se quedaba para siempre
        fid, ruta = self.repartido(2)
        d = cola.carpeta_trozos(ruta, fid)
        cola.deshacer_equipo(fid)                          # limpia los trozos y el archivo deja de estar «en equipo»
        os.makedirs(d)
        import time
        cola.barrer_restos(ahora=time.time() + 60)          # aún no: el nodo podría seguir escribiendo
        self.assertTrue(os.path.exists(d))
        cola.barrer_restos(ahora=time.time() + 700)
        self.assertFalse(os.path.exists(d))
        self.assertEqual(db.db().execute("SELECT COUNT(*) FROM restos").fetchone()[0], 0)

    def test_barrer_no_toca_un_archivo_repartido_otra_vez(self):
        fid, ruta = self.repartido(2)
        d = cola.carpeta_trozos(ruta, fid)
        os.makedirs(d, exist_ok=True)
        db.db().execute("INSERT OR REPLACE INTO restos(dir, desde) VALUES(?, 0)", (d,))
        cola.barrer_restos()
        self.assertTrue(os.path.exists(d))

    def test_latido_de_trozo_y_nodo_caido(self):
        fid, _ = self.repartido(2)
        t = cola.asignar_trozo(PC, {"cpu": 1}, self.puede)
        self.assertEqual(cola.progreso(PC, [{"fid": t["fid"], "pct": 50}]), [])
        self.assertEqual(cola.vivo(t["fid"])["de"], fid)
        # el aviso decía «no estaba convirtiendo nada» con un trozo entre manos (prueba en Odin, 2026-12-12)
        self.assertEqual(len(cola.devolver_del_nodo("pc")), 1)
        self.assertIsNone(cola.vivo(t["fid"]))
        self.assertIsNotNone(cola.asignar_trozo(ODIN, {"cpu": 1}, self.puede))

    def test_borrar_biblioteca_con_trabajos_en_marcha(self):
        """Borrar una biblioteca dejaba sus trozos en la carpeta del vídeo y el archivo «pendiente» sin biblioteca
        (prueba en Odin, 2026-12-12). Lo que está en marcha se cancela (el nodo lo ve en su latido); «cambiando» sigue."""
        fid, ruta = self.repartido(2)
        d = cola.carpeta_trozos(ruta, fid)
        os.makedirs(d, exist_ok=True)
        otro, _ = self.archivo(estado="en_curso", nombre="b.mkv")
        db.db().execute("UPDATE archivos SET nodo='pc' WHERE id=?", (otro,))
        cambia, _ = self.archivo(estado="cambiando", nombre="c.mkv")
        cola.quitar_biblioteca(1)
        self.assertFalse(os.path.exists(d))
        self.assertEqual([r[0] for r in db.db().execute("SELECT id FROM archivos")], [cambia])
        self.assertEqual(db.db().execute("SELECT count(*) FROM trozos").fetchone()[0], 0)
        self.assertEqual(cola.progreso(PC, [{"fid": otro, "pct": 10}]), [otro])

    def test_trozo_atascado_se_libera(self):
        """Un trozo con ffmpeg congelado dejaba el archivo en «equipo» para siempre (revisión 2026-12-12)."""
        self.repartido(2)
        t = cola.asignar_trozo(PC, {"cpu": 1}, self.puede)
        cola.progreso(PC, [{"fid": t["fid"], "pct": 30, "fase": "convirtiendo"}])
        cola._vivos[t["fid"]]["mov"] -= cola.ATASCO_SEG + 1
        self.assertEqual(cola.progreso(PC, [{"fid": t["fid"], "pct": 30, "fase": "convirtiendo"}]), [t["fid"]])
        self.assertIsNotNone(cola.asignar_trozo(ODIN, {"cpu": 1}, self.puede))

    def test_recuperar_deshace_lo_que_se_cortaba(self):
        fid, _ = self.archivo(estado="en_curso")
        cola.a_trocear(fid)
        cola.recuperar()
        self.assertEqual(self.estado(fid)["estado"], "pendiente")


if __name__ == "__main__":
    unittest.main()
