"""Editor de cortes: anuncios propuestos (negro + silencio), tramos que se conservan y recorte sin recodificar."""
import pathlib
import os
import shutil
import subprocess
import tempfile
import unittest

from forjarr import editor as ed

SALIDA = """[blackdetect @ 0x1] black_start:100.0 black_end:100.6 black_duration:0.6
[silencedetect @ 0x2] silence_start: 99.9
[silencedetect @ 0x2] silence_end: 100.8 | silence_duration: 0.9
[blackdetect @ 0x1] black_start:500.0 black_end:500.4 black_duration:0.4
"""


class Marcas(unittest.TestCase):
    def test_negro_con_silencio(self):
        negros, sil = ed.leer_marcas(SALIDA)
        self.assertEqual(negros, [(100.0, 100.6), (500.0, 500.4)])
        self.assertEqual(sil, [(99.9, 100.8)])
        self.assertEqual(ed.puntos(negros, sil), [100.3])        # el negro sin silencio (500) es un cambio de escena

    def test_tanda_de_anuncios(self):
        pts = [30, 600, 630, 660, 700, 760, 1500, 1520, 3550]   # 30: cabecera; 1500-1520: solo dos; 3550: créditos
        self.assertEqual(ed.propuestas(pts, 3600), [[600, 760]])

    def test_tanda_demasiado_larga_no(self):
        pts = list(range(600, 1300, 100))                        # 11 min: no es una pausa publicitaria
        self.assertEqual(ed.propuestas(pts, 3600), [])


class Tramos(unittest.TestCase):
    def test_limpiar_y_conservar(self):
        self.assertEqual(ed.limpiar([[50, 10], [40, 60], [100, 100.5], [-5, 2], [3590, 4000]], 3600),
                         [[0.0, 2.0], [10.0, 60.0], [3590.0, 3600.0]])
        self.assertEqual(ed.conservar([[10, 60], [3590, 3600]], 3600), [(0.0, 10.0), (60.0, 3590.0)])
        self.assertEqual(ed.conservar([], 100), [(0.0, 100.0)])

    def test_lista_concat(self):
        l = ed.lista_concat("/m/It's.mkv", [(0, 10), (60, 90.5)])
        self.assertIn(r"file '/m/It'\''s.mkv'" + "\ninpoint 0.000\noutpoint 10.000\n", l)
        self.assertIn("inpoint 60.000\noutpoint 90.500", l)

    def test_previa_para_cualquier_navegador(self):
        c = ed.previa_cmd("/a.mkv", 75.5, hdr=True)
        self.assertEqual(c[c.index("-ss") + 1], "75.500")
        self.assertIn("frag_keyframe+empty_moov+default_base_moof", c)
        self.assertIn("tonemap", c[c.index("-vf") + 1])
        self.assertEqual(c[-1], "pipe:1")


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class RecorteReal(unittest.TestCase):
    def test_quita_un_tramo_con_audio_y_subtitulos(self):
        d = tempfile.mkdtemp()
        src, out = os.path.join(d, "a.mkv"), os.path.join(d, "b.mkv")
        srt = os.path.join(d, "s.srt")
        pathlib.Path(srt).write_text("1\n00:00:01,000 --> 00:00:03,000\nhola\n\n2\n00:00:25,000 --> 00:00:27,000\nadios\n")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=30:r=25", "-f", "lavfi", "-i", "sine=d=30",
                        "-i", srt, "-map", "0", "-map", "1", "-map", "2", "-c:v", "libx264", "-g", "25", "-c:a", "aac", "-c:s", "srt", src], check=True)
        esperado = ed.recortar(src, [[10, 20]], 30, out)
        self.assertAlmostEqual(esperado, 20)
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "csv=p=0", out],
                           capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(x for x in p if not x[0].isdigit()), ["audio", "subtitle", "video"])
        self.assertAlmostEqual(float([x for x in p if x[0].isdigit()][0]), 20, delta=1.5)
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
