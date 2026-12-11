"""Descomprimir .rar dentro de las bibliotecas (unar)."""
import pathlib
import os
import subprocess
import tempfile
import unittest
import unittest.mock as mock

from forjarr import rar


class Juegos(unittest.TestCase):
    def test_partes_y_sueltos(self):
        g = rar.juegos(["Peli.part2.rar", "Peli.part1.rar", "Peli.part3.rar", "Otra.rar", "Otra.r00", "Otra.r01",
                        "Falta.part2.rar", "suelto.r00", "peli.mkv"])
        self.assertEqual(g["Peli.part1.rar"], ["Peli.part1.rar", "Peli.part2.rar", "Peli.part3.rar"])
        self.assertEqual(g["Otra.rar"], ["Otra.rar", "Otra.r00", "Otra.r01"])
        self.assertNotIn("Falta.part2.rar", g)        # sin parte 1 no se empieza
        self.assertEqual(len(g), 2)


class Descomprimir(unittest.TestCase):
    def setUp(self):
        rar.fallidos.clear()
        self.d = tempfile.mkdtemp()
        for f in ("P.part1.rar", "P.part2.rar"):
            open(os.path.join(self.d, f), "w").close()

    def falso_unar(self, ficheros):
        def run(cmd, **kw):
            if cmd[0] == "unar":
                out = cmd[cmd.index("-o") + 1]
                os.makedirs(out, exist_ok=True)
                for f in ficheros:
                    open(os.path.join(out, f), "w").close()
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return run

    def test_saca_el_video_y_borra_los_volumenes(self):
        with mock.patch.object(rar.subprocess, "run", self.falso_unar(["P.mkv", "sample.mkv", "info.nfo"])):
            v = rar.descomprimir(self.d, "P.part1.rar", ["P.part1.rar", "P.part2.rar"], log=lambda m: None)
        self.assertEqual(v, [os.path.join(self.d, "P.mkv")])
        self.assertEqual(sorted(os.listdir(self.d)), ["P.mkv"])        # ni rar, ni muestra, ni carpeta temporal

    def test_incompleto_no_toca_nada_y_no_reintenta(self):
        fallo = mock.Mock(return_value=subprocess.CompletedProcess([], 1, "", ""))
        with mock.patch.object(rar.subprocess, "run", fallo):
            self.assertEqual(rar.descomprimir(self.d, "P.part1.rar", ["P.part1.rar", "P.part2.rar"]), [])
            rar.descomprimir(self.d, "P.part1.rar", ["P.part1.rar", "P.part2.rar"])
        self.assertEqual(fallo.call_count, 1)                           # mismo archivo sin cambios: no se repite
        self.assertEqual(len(os.listdir(self.d)), 2)

    def test_no_pisa_un_video_que_ya_existe(self):
        pathlib.Path(self.d, "P.mkv").write_text("mio")
        with mock.patch.object(rar.subprocess, "run", self.falso_unar(["P.mkv"])):
            self.assertEqual(rar.descomprimir(self.d, "P.part1.rar", ["P.part1.rar", "P.part2.rar"], log=lambda m: None), [])
        self.assertEqual(pathlib.Path(self.d, "P.mkv").read_text(), "mio")
        self.assertIn("P.part1.rar", os.listdir(self.d))


if __name__ == "__main__":
    unittest.main()
