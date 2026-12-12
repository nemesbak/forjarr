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


class VaciarPapelera(unittest.TestCase):
    def test_borra_solo_los_dias_viejos(self):
        """La papelera crecía sin fin: nada la vaciaba (revisión 2026-12-12)."""
        d = tempfile.mkdtemp()
        for dia in ("20261001", "20261205", "20261212", "otra"):
            os.makedirs(os.path.join(d, dia, "x"))
            open(os.path.join(d, dia, "x", "a.mkv"), "w").close()
        hoy = __import__("datetime").date(2026, 12, 12)
        self.assertEqual(server.vaciar_papelera(d, 30, hoy), 1)
        self.assertEqual(sorted(os.listdir(d)), ["20261205", "20261212", "otra"])
        self.assertEqual(server.vaciar_papelera(d, 0, hoy), 0)          # 0 = nunca
        self.assertEqual(server.vaciar_papelera("", 30, hoy), 0)
