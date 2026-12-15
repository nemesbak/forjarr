import os
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock as mock

from forjarr import server


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class Repaso(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = os.path.join(self.d, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=3:s=640x360:r=24",
                        "-c:v", "libx265", "-x265-params", "log-level=none", self.f], check=True)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _correr(self, escribir, sobra=None, ruta_ahora=None):
        c = mock.MagicMock()
        c.execute.return_value.fetchone.return_value = {"ruta": ruta_ahora or self.f}
        with mock.patch.object(server, "db", return_value=c), mock.patch.object(server.niv, "sobra", return_value=sobra), \
                mock.patch.object(server.niv, "arreglar") as arr, mock.patch.object(server, "avisar_servidor"):
            server.corregir_nivel({"id": 1, "ruta": self.f, "estado": "hecho"}, escribir=escribir)
        return c.execute.call_args[0], arr

    def test_de_dia_solo_marca(self):
        args, arr = self._correr(False, sobra=153)
        arr.assert_not_called()
        self.assertIn("nivel=5", args[0])

    def test_de_noche_arregla(self):
        args, arr = self._correr(True, sobra=153)
        arr.assert_called_once()
        self.assertIn("nivel=2", args[0])

    def test_bien_queda_en_1(self):
        args, _ = self._correr(False)
        self.assertIn("nivel=1", args[0])

    def test_original_danado_tambien_se_avisa(self):
        with mock.patch.object(server.encoders, "salud", return_value=(False, "Error while decoding")), \
                mock.patch.object(server, "evento") as ev, \
                mock.patch.object(server, "t", side_effect=lambda k, *a, **kw: k), \
                mock.patch.object(server, "L", return_value="es"):
            c = mock.MagicMock()
            c.execute.return_value.fetchone.return_value = {"ruta": self.f}
            with mock.patch.object(server, "db", return_value=c), mock.patch.object(server.niv, "sobra", return_value=None):
                server.corregir_nivel({"id": 1, "ruta": self.f, "estado": "ignorado"}, escribir=False)
        self.assertIn("nivel=6", c.execute.call_args[0][0])
        self.assertEqual(ev.call_args[0][1], "ev.salud_original")

    def test_no_descodifica_marca_6(self):
        with mock.patch.object(server.encoders, "salud", return_value=(False, "Error while decoding")), \
                mock.patch.object(server, "evento") as ev, mock.patch.object(server, "t", return_value="x"), \
                mock.patch.object(server, "L", return_value="es"):
            args, _ = self._correr(False)
        self.assertIn("nivel=6", args[0])
        ev.assert_called_once()


    def test_sustituido_mientras_se_miraba_no_avisa(self):
        """El original se estaba cambiando por el convertido: falla al leerlo, pero no es un archivo dañado."""
        with mock.patch.object(server.encoders, "salud", return_value=(False, "Error while decoding")), \
                mock.patch.object(server, "evento") as ev, mock.patch.object(server, "t", return_value="x"), \
                mock.patch.object(server, "L", return_value="es"):
            args, _ = self._correr(False, ruta_ahora=self.f[:-4] + " [h265].mkv")
        ev.assert_not_called()
        self.assertNotIn("nivel=6", args[0])

class Orden(unittest.TestCase):
    def test_primero_lo_pendiente_de_noche_y_lo_de_forjarr(self):
        self.assertIn("IN (0,5)", server.SQL_NIVEL.format("0,5"))
        self.assertIn("estado='hecho' DESC", server.SQL_NIVEL)


if __name__ == "__main__":
    unittest.main()
