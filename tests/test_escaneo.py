"""Escaneo: no coger archivos que Sonarr/Radarr aún están escribiendo (Tdarr/Unmanic lo tienen)."""
import os
import shutil
import sqlite3
import tempfile
import unittest
import unittest.mock as mock

from forjarr import server


class Reciente(unittest.TestCase):
    def test_diez_minutos(self):
        st = os.stat_result((0,) * 8 + (1000.0, 0))      # st_mtime = 1000
        self.assertTrue(server.reciente(st, 1000 + 60))
        self.assertFalse(server.reciente(st, 1000 + 11 * 60))


class Despierto(unittest.TestCase):
    def test_no_falla_en_ningun_sistema(self):
        from forjarr import node
        node.despierto(True)
        node.despierto(False)


class Escaneo(unittest.TestCase):
    """El escaneo entero no debe romperse al limpiar archivos que ya no están (fallo del 2026-12-10)."""

    def test_quita_lo_que_ya_no_esta(self):
        d = tempfile.mkdtemp()
        c = sqlite3.connect(":memory:", isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("CREATE TABLE bibliotecas (id, nombre, ruta, perfil, escaneando, escaneada)")
        c.execute("CREATE TABLE archivos (biblioteca, ruta, mtime, size, estado, motivo)")
        c.execute("INSERT INTO bibliotecas VALUES (1, 'b', ?, 1, 0, NULL)", (d,))
        c.execute("INSERT INTO archivos VALUES (1, ?, 1, 1, 'pendiente', NULL)", (os.path.join(d, "ya-no.mkv"),))
        with mock.patch.object(server, "db", return_value=c), mock.patch.object(server, "perfil", return_value={}),                 mock.patch.object(server, "evento") as ev, mock.patch.object(server, "t", return_value="x"),                 mock.patch.object(server, "L", return_value="es"), mock.patch.object(server, "descomprimir_rar", return_value=[]):
            server.escanear(1)
        self.assertFalse([x for x in ev.call_args_list if x[0][0] == "error"], ev.call_args_list)
        self.assertEqual(c.execute("SELECT count(*) FROM archivos").fetchone()[0], 0)
        shutil.rmtree(d)

    def test_lo_reciente_se_repasa_pronto(self):
        """Un vídeo recién copiado se salta, pero no debe esperar a la pasada de 6 h (biblioteca nueva = «0 vídeos»)."""
        d = tempfile.mkdtemp()
        open(os.path.join(d, "nuevo.mkv"), "wb").close()
        c = sqlite3.connect(":memory:", isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("CREATE TABLE bibliotecas (id, nombre, ruta, perfil, escaneando, escaneada)")
        c.execute("CREATE TABLE archivos (biblioteca, ruta, mtime, size, estado, motivo)")
        c.execute("INSERT INTO bibliotecas VALUES (1, 'b', ?, 1, 0, NULL)", (d,))
        server.estado_srv["repasar"].pop(1, None)
        with mock.patch.object(server, "db", return_value=c), mock.patch.object(server, "perfil", return_value={}),                 mock.patch.object(server, "evento"), mock.patch.object(server, "t", return_value="x"),                 mock.patch.object(server, "L", return_value="es"), mock.patch.object(server, "descomprimir_rar", return_value=[]):
            server.escanear(1)
        cuando = server.estado_srv["repasar"].pop(1)
        self.assertLessEqual(cuando, server.time.time() + server.RECIENTE_S + 120)
        shutil.rmtree(d)

    def _con_diez(self, d):
        c = sqlite3.connect(":memory:", isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("CREATE TABLE bibliotecas (id, nombre, ruta, perfil, escaneando, escaneada)")
        c.execute("CREATE TABLE archivos (biblioteca, ruta, mtime, size, estado, motivo)")
        c.execute("INSERT INTO bibliotecas VALUES (1, 'b', ?, 1, 0, NULL)", (d,))
        for i in range(12):
            c.execute("INSERT INTO archivos VALUES (1, ?, 1, 1, 'ignorado', NULL)", (os.path.join(d, f"v{i}.mkv"),))
        with mock.patch.object(server, "db", return_value=c), mock.patch.object(server, "perfil", return_value={}),                 mock.patch.object(server, "evento") as ev, mock.patch.object(server, "t", return_value="x"),                 mock.patch.object(server, "L", return_value="es"), mock.patch.object(server, "descomprimir_rar", return_value=[]):
            server.escanear(1)
        errores = [x for x in ev.call_args_list if x[0][0] == "error"]
        return errores, c.execute("SELECT count(*) FROM archivos").fetchone()[0]

    def test_montaje_vacio_no_olvida_nada(self):
        d = tempfile.mkdtemp()
        errores, quedan = self._con_diez(d)
        self.assertTrue(errores)
        self.assertEqual(quedan, 12)
        shutil.rmtree(d)

    def test_vacia_a_proposito_no_es_error(self):
        """Carpeta legible sin vídeos pero con otras cosas (p. ej. un LEEME): no avisar cada minuto (2026-12-20)."""
        d = tempfile.mkdtemp()
        open(os.path.join(d, "LEEME.txt"), "w").close()
        errores, quedan = self._con_diez(d)
        self.assertFalse(errores)
        self.assertEqual(quedan, 0)
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
