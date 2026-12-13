"""Pruebas de las reglas de calidad y ahorro (sin ffmpeg)."""
import unittest

from forjarr import veredicto as v

PRF = {"vmaf_gpu": 90, "vmaf_cpu": 87, "max_ratio": 0.85, "a_cpu_si_falla": True, "motores": ["nvenc", "cpu"]}
SIN_CPU = dict(PRF, motores=["nvenc"])


class TestPrueba(unittest.TestCase):
    def test_bien(self):
        self.assertIsNone(v.tras_prueba(PRF, "nvenc", 0.6, 92))

    def test_margen_de_la_estimacion(self):
        self.assertIsNone(v.tras_prueba(PRF, "nvenc", 0.6, 88.5))          # 90 - 2 de margen
        self.assertEqual(v.tras_prueba(PRF, "nvenc", 0.6, 87.9)["estado"], "solo_cpu")

    def test_gpu_sin_cpu_en_el_perfil_se_salta(self):
        r = v.tras_prueba(SIN_CPU, "nvenc", 0.6, 80)
        self.assertEqual(r["estado"], "saltado")
        self.assertEqual(r["vmaf"], 80)

    def test_cpu_usa_su_minimo(self):
        self.assertIsNone(v.tras_prueba(PRF, "cpu", 0.6, 86))
        self.assertEqual(v.tras_prueba(PRF, "cpu", 0.6, 84)["estado"], "saltado")

    def test_no_compensa(self):
        self.assertIsNone(v.tras_prueba(PRF, "cpu", 0.87, None))
        self.assertIn("no compensa", v.tras_prueba(PRF, "cpu", 0.9, None)["motivo"])

    def test_sin_medidas_sigue(self):
        self.assertIsNone(v.tras_prueba(PRF, "nvenc", None, None))


class TestSubirCalidad(unittest.TestCase):
    def test_por_debajo_del_minimo_se_prueba_mas_calidad(self):
        self.assertTrue(v.subir_calidad(78.9, 84))
        self.assertFalse(v.subir_calidad(86.0, 84))
        self.assertFalse(v.subir_calidad(None, 84))
        self.assertFalse(v.subir_calidad(70.0, 0))


class TestRitmo(unittest.TestCase):
    def test_pronto_para_decidir(self):
        self.assertIsNone(v.a_ritmo(PRF, "nvenc", 1000, 500, 10))

    def test_corta_si_va_a_pesar_de_mas(self):
        self.assertIsNone(v.a_ritmo(PRF, "cpu", 1000, 200, 25))           # previsto 800 < 892
        r = v.a_ritmo(PRF, "cpu", 1000, 250, 25, seg=60)                    # previsto 1000
        self.assertEqual((r["estado"], r["seg"]), ("saltado", 60))
        self.assertEqual(v.a_ritmo(PRF, "nvenc", 1000, 250, 25)["estado"], "solo_cpu")


class TestFinal(unittest.TestCase):
    def test_entrega(self):
        self.assertIsNone(v.final(PRF, "nvenc", 1000, 700, 92, 60))

    def test_vmaf_bajo(self):
        self.assertEqual(v.final(PRF, "nvenc", 1000, 700, 89, 60)["estado"], "solo_cpu")
        self.assertEqual(v.final(PRF, "cpu", 1000, 700, 86, 60)["estado"], "saltado")

    def test_tamano(self):
        r = v.final(PRF, "cpu", 1000, 900, None, 60)
        self.assertEqual((r["estado"], r["nuevo"]), ("saltado", 900))

    def test_fallo_de_ffmpeg(self):
        self.assertEqual(v.tras_fallo(PRF, "nvenc", "x")["estado"], "solo_cpu")
        self.assertIsNone(v.tras_fallo(PRF, "cpu", "x"))
        self.assertIsNone(v.tras_fallo(SIN_CPU, "nvenc", "x"))      # antes se quedaba «solo CPU» sin CPU en el perfil


class TestEspacio(unittest.TestCase):
    """Objetivo «espacio» (como Tdarr): convertir siempre sin comprobar la calidad; solo que pese menos."""
    E = dict(PRF, codec="hevc", objetivo="espacio", vmaf=True, prueba=True, calidad_auto=True)

    def test_sin_calidad_ni_cpu(self):
        e = v.efectivo(self.E)
        self.assertEqual((e["vmaf"], e["prueba"], e["calidad_auto"], e["a_cpu_si_falla"]), (False, False, False, False))
        self.assertIsNone(v.final(e, "nvenc", 100, 95, 60.0, 10))          # VMAF 60: se entrega igual
        self.assertEqual(v.final(e, "nvenc", 100, 101, None, 10)["estado"], "saltado")   # más grande: no
        self.assertIsNone(v.tras_fallo(e, "nvenc", "x"))

    def test_calidad_no_cambia(self):
        self.assertIs(v.efectivo(PRF), PRF)
        self.assertIs(v.efectivo(dict(self.E, codec="copiar"))["prueba"], True)


if __name__ == "__main__":
    unittest.main()
