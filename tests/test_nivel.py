"""Level HEVC: los codificadores por GPU (AMF) escribían 5.2 en 1080p y teles Android con decodificador hasta 5.1 no
reproducían el archivo. Ahora se escribe el level justo para la resolución y los fps de salida."""
import os
import shutil
import subprocess
import tempfile
import unittest

from forjarr import encoders as e


class Nivel(unittest.TestCase):
    def test_tabla(self):
        self.assertEqual(e.nivel_hevc(1920, 1080, 23.976), 123)     # 4.1
        self.assertEqual(e.nivel_hevc(1920, 1080, 50), 126)         # 4.2
        self.assertEqual(e.nivel_hevc(1920, 1080, 0), 126)          # fps desconocidos: se supone 60
        self.assertEqual(e.nivel_hevc(3840, 2160, 24), 150)         # 5.0
        self.assertEqual(e.nivel_hevc(3840, 2160, 60), 153)         # 5.1
        self.assertEqual(e.nivel_hevc(1280, 720, 25), 123)

    def test_amf_lleva_el_nivel_y_cpu_no(self):
        info = {"width": 1920, "height": 1080, "fps": 23.976}
        _, a = e.video_args("hevc", "amf", {}, info)
        # AMF: su propia opción; hevc_metadata rompía cada conversión con «Invalid data found» (9-11 dic 2026)
        self.assertEqual(a[a.index("-level") + 1], "4.1")
        self.assertNotIn("-bsf:v", a)
        _, a = e.video_args("hevc", "cpu", {}, info)            # x265 ya pone el suyo bien
        self.assertNotIn("-bsf:v", a)
        _, a = e.video_args("av1", "amf", {}, info)
        self.assertNotIn("-bsf:v", a)

    def test_con_reescalado_cuenta_la_salida(self):
        _, a = e.video_args("hevc", "nvenc", {"max_alto": 1080}, {"width": 3840, "height": 2160, "fps": 24})
        self.assertEqual(a[a.index("-level") + 1], "4.1")

    def test_ninguna_gpu_usa_hevc_metadata(self):
        """Con NVENC el filtro tiraba paquetes con SEI de subtítulos (Disney+, Spidey): salía roto con rc 0 y se repetía
        en CPU (prueba en Odin, 2026-12-12). Todas las GPU usan su propia opción -level."""
        info = {"width": 3840, "height": 2160, "fps": 24}
        for m in ("nvenc", "qsv", "vaapi", "amf"):
            _, a = e.video_args("hevc", m, {}, info)
            self.assertNotIn("-bsf:v", a, m)
            self.assertEqual(a[a.index("-level") + 1], "5", m)      # 150 → «5», no «5.0» (qsv/vaapi no lo aceptan)


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class Real(unittest.TestCase):
    def test_el_mkv_queda_con_el_nivel_nuevo(self):
        d = tempfile.mkdtemp()
        out = os.path.join(d, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=1:s=1920x1080:r=24",
                        "-c:v", "libx265", "-x265-params", "level-idc=52:log-level=error",
                        "-bsf:v", "hevc_metadata=level=123", out], check=True)
        lv = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=level",
                             "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
        self.assertEqual(lv, "123")
        shutil.rmtree(d)



class Repaso(unittest.TestCase):
    """El repaso nocturno de archivos ya hechos: qué se toca y qué no."""
    def info(self, level, h=1080, br=6000000, dv=False):
        v = {"codec_type": "video", "codec_name": "hevc", "width": 1920, "height": h, "avg_frame_rate": "24000/1001",
             "level": level, "side_data_list": [{"side_data_type": "DOVI configuration record"}] if dv else []}
        return {"streams": [v], "format": {"bit_rate": str(br), "duration": "100"}}

    def test_que_se_corrige(self):
        from forjarr import nivel
        self.assertEqual(nivel.sobra(self.info(156)), 153)      # nunca por debajo de 5.1
        self.assertIsNone(nivel.sobra(self.info(153)))                  # 5.1 ya vale
        self.assertIsNone(nivel.sobra(self.info(156, h=2160)))          # 4K: no se toca
        self.assertIsNone(nivel.sobra(self.info(156, dv=True)))         # Dolby Vision: no se toca
        self.assertEqual(nivel.sobra(self.info(186, br=50000000)), 156)  # mucho bitrate: el level que lo cubre


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class RepasoReal(unittest.TestCase):
    def test_arreglar_cambia_el_level_y_deja_pistas(self):
        from forjarr import nivel
        d = tempfile.mkdtemp()
        a = os.path.join(d, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=2:s=1920x1080:r=24", "-f", "lavfi",
                        "-i", "sine=d=2", "-c:v", "libx265", "-x265-params", "level-idc=52:log-level=error", "-c:a", "aac",
                        "-metadata:s:a:0", "language=spa", a], check=True)
        info = e.probe(a)
        n = nivel.sobra(info)
        self.assertEqual(n, 153)
        nivel.arreglar(a, info, n)
        despues = e.probe(a)
        self.assertEqual(despues["streams"][0]["level"], 153)
        self.assertEqual(despues["streams"][1]["tags"].get("language"), "spa")
        self.assertEqual(os.listdir(d), ["a.mkv"])
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
