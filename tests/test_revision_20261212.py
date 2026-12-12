"""Fallos encontrados en la revisión del 2026-12-12 (prueba manual de la web + revisión del código)."""
import io
import os
import tempfile
import unittest
import unittest.mock as mock

from forjarr import node, server


class Papelera(unittest.TestCase):
    def test_ruta_en_papelera(self):
        self.assertEqual(server.en_papelera("/p", "/mnt/user/datos/a.mkv", "20261212").replace("\\", "/"),
                         "/p/20261212/mnt/user/datos/a.mkv")

    @unittest.skipUnless(os.name == "nt", "rutas con unidad solo en Windows")
    def test_otra_unidad_en_windows(self):
        # relpath(viejo, "/") lanzaba ValueError con el original en otra unidad
        self.assertEqual(server.en_papelera(r"C:\p", r"D:\cine\a.mkv", "20261212"), r"C:\p\20261212\D\cine\a.mkv")

    def test_si_falla_el_cambio_el_original_vuelve(self):
        d = tempfile.mkdtemp()
        viejo, parte = os.path.join(d, "a.mkv"), os.path.join(d, ".forjarr-1.part")
        for f in (viejo, parte):
            with open(f, "w") as fh:
                fh.write(f)
        with mock.patch.object(server.os, "replace", side_effect=OSError("disco lleno")), self.assertRaises(OSError):
            server.sustituir(viejo, os.path.join(d, "a h265.mkv"), parte, os.path.join(d, "papelera"))
        self.assertTrue(os.path.exists(viejo))


class EntregaTardia(unittest.TestCase):
    def test_no_acepta_lo_que_ya_tiene_otro(self):
        fila = {"id": 5, "estado": "en_curso", "nodo": "b", "ruta": "/x.mkv", "intentos": 0}
        c = mock.Mock()
        c.execute.return_value.fetchone.return_value = fila
        with mock.patch.object(server, "db", return_value=c), mock.patch.object(server, "cambiar") as cam, \
                mock.patch.object(server.threading, "Thread") as hilo:
            r = server.resultado({"id": "a", "nombre": "A"}, {"fid": 5, "estado": "entregado"})
        self.assertFalse(r["ok"])
        hilo.assert_not_called()
        cam.assert_not_called()


class EscaneoCarpetaVacia(unittest.TestCase):
    def test_no_olvida_la_biblioteca(self):
        import sqlite3
        d = tempfile.mkdtemp()
        c = sqlite3.connect(":memory:", isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("CREATE TABLE bibliotecas (id, nombre, ruta, perfil, escaneando, escaneada)")
        c.execute("CREATE TABLE archivos (biblioteca, ruta, mtime, size, estado, motivo)")
        c.execute("INSERT INTO bibliotecas VALUES (1, 'b', ?, 1, 0, NULL)", (d,))
        for i in range(10):
            c.execute("INSERT INTO archivos VALUES (1, ?, 1, 1, 'pendiente', NULL)", (os.path.join(d, f"{i}.mkv"),))
        with mock.patch.object(server, "db", return_value=c), mock.patch.object(server, "perfil", return_value={}), \
                mock.patch.object(server, "evento"), mock.patch.object(server, "L", return_value="es"), \
                mock.patch.object(server, "descomprimir_rar", return_value=[]):
            server.escanear(1)
        self.assertEqual(c.execute("SELECT count(*) FROM archivos").fetchone()[0], 10)


class Descarga(unittest.TestCase):
    def _trabajo(self, respuestas):
        t = node.Trabajo.__new__(node.Trabajo)
        t.fid, t.d, t._cancel = 9, {"ruta": "/a.mkv", "size": 10}, False
        t.n = mock.Mock(servidor="http://s", _cab=lambda: {})
        r = iter(respuestas)

        def abrir(*_a, **_k):
            st, cuerpo = next(r)
            m = mock.MagicMock(status=st)
            m.__enter__.return_value = m
            m.read.side_effect = io.BytesIO(cuerpo).read
            return m
        return t, abrir

    def test_sin_range_empieza_de_cero(self):
        t, abrir = self._trabajo([(200, b"0123456789")])
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "src-9.mkv"), "wb") as f:
            f.write(b"01234")                       # media descarga anterior
        with mock.patch.object(node.encoders, "tmpdir", return_value=d), \
                mock.patch.object(node.urllib.request, "urlopen", abrir):
            ruta = t._descargar()
        with open(ruta, "rb") as f:
            self.assertEqual(f.read(), b"0123456789")

    def test_no_pide_sin_fin(self):
        t, abrir = self._trabajo([(200, b"0123")] + [(206, b"")] * 5)
        with mock.patch.object(node.encoders, "tmpdir", return_value=tempfile.mkdtemp()), \
                mock.patch.object(node.urllib.request, "urlopen", abrir), self.assertRaises(RuntimeError):
            t._descargar()


if __name__ == "__main__":
    unittest.main()


class RestosDelNodo(unittest.TestCase):
    def test_al_arrancar_quita_lo_de_trabajos_cortados(self):
        """Un nodo parado a mitad dejaba src-/out-/.prog en su temporal para siempre (1,3 GB en Odin, 2026-12-12)."""
        import time
        d = tempfile.mkdtemp()
        viejo = time.time() - 3 * 3600
        for n, t in (("src-7.mkv", viejo), ("out-7.mkv", time.time()), ("7.prog", time.time()),
                     ("src-9.mkv", time.time()), ("otro.txt", viejo)):
            open(os.path.join(d, n), "w").close()
            os.utime(os.path.join(d, n), (t, t))
        with mock.patch.dict(os.environ, {"FORJARR_TMP": d}):
            node.limpiar_restos()
        self.assertEqual(sorted(os.listdir(d)), ["otro.txt", "src-9.mkv"])     # descarga reciente: se reanuda

    def test_en_marcha_no_toca_lo_de_sus_trabajos(self):
        import time
        d = tempfile.mkdtemp()
        viejo = time.time() - 3 * 3600
        for n in ("src-5.mkv", "out-5.mkv", "5.prog", "src-50000003.mkv", "src-6.mkv", "out-6.mkv"):
            open(os.path.join(d, n), "w").close()
            os.utime(os.path.join(d, n), (viejo, viejo))
        with mock.patch.dict(os.environ, {"FORJARR_TMP": d}):
            node.limpiar_restos(activos={5, 50000003})
        self.assertEqual(sorted(os.listdir(d)), ["5.prog", "out-5.mkv", "src-5.mkv", "src-50000003.mkv"])


class CancelarConSalidaDirecta(unittest.TestCase):
    def test_el_part_junto_al_original_se_borra(self):
        """Al cancelar (p. ej. se borró la biblioteca) el .part de la salida directa se quedaba junto al original
        (prueba en Odin, 2026-12-12)."""
        import sys
        d = tempfile.mkdtemp()
        out = os.path.join(d, ".forjarr-9.part")
        open(out, "w").close()
        t = node.Trabajo.__new__(node.Trabajo)
        t.fid, t._cancel, t.prog = 9, True, os.path.join(d, "9.prog")
        with self.assertRaises(node.Cancelado):
            t._ejecutar([sys.executable, "-c", "import time; time.sleep(60)"], {}, out, 100, 100)
        self.assertFalse(os.path.exists(out))


class CancelarEnLaPrueba(unittest.TestCase):
    def test_calidad_a_medida_para_si_se_cancela(self):
        """Cancelado en la fase «probando», seguía 6 min de pruebas de calidad a medida (prueba en Odin, 2026-12-12)."""
        from forjarr import encoders
        d = tempfile.mkdtemp()
        src = os.path.join(d, "a.mkv")
        open(src, "w").close()
        t = node.Trabajo.__new__(node.Trabajo)
        t.fid, t._cancel, t.motor = 9, False, "cpu"
        t.d = {"ruta": src, "parte": os.path.join(d, ".forjarr-9.part"), "size": 1000, "codec": "hevc",
               "perfil": {"codec": "hevc", "contenedor": "mp4", "vmaf": True, "prueba": True}}
        t.n = mock.Mock(local=lambda x: x, cfg={"salida_directa": True}, caps={"vmaf": True})
        llamadas = []

        def prueba(*_a, **_k):
            llamadas.append(1)
            t._cancel = True                 # el servidor lo cancela mientras prueba
            return 0.5, 99.0                 # sobra calidad: pediría más pasos de calidad a medida
        with mock.patch.dict(os.environ, {"FORJARR_TMP": d}), mock.patch.object(encoders, "probe", return_value={"streams": [], "format": {}}), \
                mock.patch.object(encoders, "resumen", return_value={"dur": 100}), \
                mock.patch.object(encoders, "prueba", side_effect=prueba), self.assertRaises(node.Cancelado):
            t._correr()
        self.assertEqual(len(llamadas), 1)


class Entrelazado(unittest.TestCase):
    """Un 1080i salía en HEVC con los campos tal cual: muchas teles/apps no desentrelazan HEVC → peines al moverse
    (prueba en Odin, 2026-12-12). Ahora se desentrelaza solo, y el VMAF compara contra el original desentrelazado igual."""

    def info(self, orden):
        from forjarr import encoders
        p = {"streams": [{"codec_type": "video", "codec_name": "mpeg2video", "width": 1920, "height": 1080, "field_order": orden}],
             "format": {"duration": "60"}}
        return encoders.resumen(p, 1000)

    def test_solo_si_viene_entrelazado(self):
        from forjarr import encoders as e
        self.assertTrue(self.info("tb")["entrelazado"])
        self.assertFalse(self.info("progressive")["entrelazado"])
        vf, _ = e.video_args("hevc", "nvenc", {}, self.info("tt"))
        self.assertTrue(vf[1].startswith("bwdif"), vf)
        vf, _ = e.video_args("hevc", "nvenc", {}, self.info("progressive"))
        self.assertNotIn("bwdif", vf[1])

    def test_no_dos_veces_y_referencia_igual(self):
        from forjarr import encoders as e
        prf = {"extras": [{"id": "desentrelazar"}]}
        vf, _ = e.video_args("hevc", "cpu", prf, self.info("tt"))
        self.assertEqual(vf[1].count("bwdif"), 1)
        self.assertIn("bwdif", e.ajuste_referencia({}, self.info("tt"))[0])
        self.assertNotIn("bwdif", e.ajuste_referencia({"entrelazado": "conservar"}, self.info("tt"))[0])
        vf, _ = e.video_args("hevc", "cpu", {"entrelazado": "conservar"}, self.info("tt"))
        self.assertNotIn("bwdif", vf[1])
