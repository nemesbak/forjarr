"""«Sin recodificar», contenedores y pasos de subtítulos."""
import unittest

from forjarr import encoders as e

_bin = e.ffmpeg_bin


def setUpModule():
    e.ffmpeg_bin = lambda *a: "ffmpeg"


def tearDownModule():
    e.ffmpeg_bin = _bin


V = {"index": 0, "codec_type": "video", "codec_name": "hevc", "width": 1920, "height": 1080}
A = lambda i, c, l, d=0, ch=6: {"index": i, "codec_type": "audio", "codec_name": c, "channels": ch, "tags": {"language": l}, "disposition": {"default": d}}
S = lambda i, c, l, d=0, f=0, tit="": {"index": i, "codec_type": "subtitle", "codec_name": c, "tags": {"language": l, "title": tit}, "disposition": {"default": d, "forced": f}}
P = {"streams": [V, A(1, "ac3", "spa", 1), A(2, "truehd", "eng", 0, 8), S(3, "subrip", "eng", 1), S(4, "hdmv_pgs_subtitle", "spa"), S(5, "subrip", "spa", 0, 1)],
     "format": {"duration": "60"}}


def prf(*ex, cont="mkv"):
    return {"codec": "copiar", "contenedor": cont, "audio": "copiar", "extras": [dict(x, on=True) for x in ex]}


def cmd(p, cont="mkv"):
    return e.comando("a.mkv", "b." + cont, P, "copiar", "cpu", p, "x")[0]


class TestRemux(unittest.TestCase):
    def test_copia_el_video(self):
        c = cmd(prf())
        self.assertIn("-c:v", c)
        self.assertEqual(c[c.index("-c:v") + 1], "copy")
        self.assertNotIn("-hwaccel", c)

    def test_sin_pasos_no_cambia_nada(self):
        self.assertFalse(e.remux_cambia(P, prf(), "/x/a.mkv"))

    def test_otro_contenedor_cambia(self):
        self.assertTrue(e.remux_cambia(P, prf(cont="mp4"), "/x/a.mkv"))

    def test_anadir_ac3_que_ya_esta_no_cambia(self):
        x = {"id": "audio_anadir", "idioma": "es", "criterio": "mejor", "formatos": [], "a": "ac3", "canales": "6", "si_falta": True}
        self.assertFalse(e.remux_cambia(P, prf(x), "/x/a.mkv"))

    def test_quitar_cambia_y_luego_ya_no(self):
        x = {"id": "audio_quitar", "formatos": ["truehd"]}
        self.assertTrue(e.remux_cambia(P, prf(x), "/x/a.mkv"))
        hecho = dict(P, streams=[s for s in P["streams"] if s.get("codec_name") != "truehd"])
        self.assertFalse(e.remux_cambia(hecho, prf(x), "/x/a.mkv"))

    def test_nombre_no_cambia(self):
        self.assertEqual(e.nombre_nuevo("Peli x264.mkv", "copiar", "mp4"), "Peli x264.mp4")


class TestContenedores(unittest.TestCase):
    def test_mp4_truehd_a_eac3_y_sin_pgs(self):
        c = " ".join(cmd(prf(cont="mp4"), "mp4"))
        self.assertIn("-c:a:1 eac3", c)
        self.assertIn("-c:a:0 copy", c)
        self.assertNotIn("0:4", c)          # PGS fuera
        self.assertIn("-tag:v hvc1", c)

    def test_webm_todo_a_opus_y_vtt(self):
        c = " ".join(cmd(prf(cont="webm"), "webm"))
        self.assertIn("-c:a:0 libopus", c)
        self.assertIn("-c:s:0 webvtt", c)
        self.assertNotIn("movflags", c)


class TestSubtitulos(unittest.TestCase):
    def test_castellano_primero_forzados_delante(self):
        c = cmd(prf({"id": "subs_ordenar", "idioma": "es", "forzados": True}))
        maps = [c[i + 1] for i, x in enumerate(c) if x == "-map" and c[i + 1][2:].isdigit() and int(c[i + 1][2:]) >= 3]
        self.assertEqual(maps, ["0:5", "0:4", "0:3"])
        self.assertEqual(c[c.index("-disposition:s:0") + 1], "default+forced")
        self.assertEqual(c[c.index("-disposition:s:2") + 1], "0")

    def test_ya_ordenado_no_cambia(self):
        # forzado castellano ya delante y principal: no debe volver a la cola en cada escaneo
        hecho = dict(P, streams=[V, A(1, "ac3", "spa", 1), S(5, "subrip", "spa", 1, 1), S(4, "hdmv_pgs_subtitle", "spa"), S(3, "subrip", "eng")])
        self.assertFalse(e.remux_cambia(hecho, prf({"id": "subs_ordenar", "idioma": "es", "forzados": True}), "/x/a.mkv"))

    def test_quitar_pgs(self):
        c = " ".join(cmd(prf({"id": "subs_quitar", "formatos": ["pgs"]})))
        self.assertNotIn("0:4", c)
        self.assertTrue(e.remux_cambia(P, prf({"id": "subs_quitar", "formatos": ["pgs"]}), "/x/a.mkv"))


if __name__ == "__main__":
    unittest.main()
