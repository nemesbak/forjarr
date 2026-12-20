"""Capitana Marvel (DTS:X, ffmpeg no lo conoce) fallaba en cada intento con «Invalid argument»; dos Arrow con vídeo
cifrado («encv») quedaban en error «sin vídeo». Ahora se apartan con su motivo. Y la portada se descodifica: copiarla
obligaba a ffmpeg a leer el archivo entero (más de 5 min por la red)."""
import os
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock as mock

from forjarr import encoders as e
from forjarr import server


def probe(*extra):
    return {"streams": [{"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080}, *extra],
            "format": {"duration": "100"}}


class Raras(unittest.TestCase):
    def test_dtsx(self):
        inf = e.resumen(probe({"codec_type": "audio", "codec_tag_string": "dtsx"}), 10**9)
        self.assertEqual(inf["raras"], ["dtsx"])
        self.assertEqual(server.decidir({}, "x.mkv", inf, {})[0], "saltado")

    def test_video_cifrado(self):
        p = {"streams": [{"codec_type": "video", "codec_name": "unknown", "codec_tag_string": "encv"}], "format": {}}
        self.assertEqual(server.decidir({}, "x.mkv", e.resumen(p, 1), {})[0], "saltado")

    def test_subs_desconocidos_sin_ceros(self):
        inf = e.resumen(probe({"index": 2, "codec_type": "subtitle", "codec_name": "unknown", "codec_tag_string": "[0][0][0][0]"}), 10**9)
        self.assertEqual(inf["raras"], ["subtitle 2"])

    def test_ya_en_hevc_no_cuenta_como_saltado(self):
        p = probe({"index": 2, "codec_type": "subtitle", "codec_name": "unknown"})
        p["streams"][0]["codec_name"] = "hevc"
        with mock.patch.object(server, "t", side_effect=lambda k, *a, **kw: k), mock.patch.object(server, "L", return_value="es"),                 mock.patch.object(server, "condiciones", return_value=None), mock.patch.object(server, "gordo", return_value=False):
            self.assertEqual(server.decidir({}, "x.mkv", e.resumen(p, 10**9), {"codec": "hevc"}), ("ignorado", "motivo.ya_esta"))

    def test_normal(self):
        self.assertEqual(e.resumen(probe({"codec_type": "audio", "codec_name": "eac3"}), 10**9)["raras"], [])


class Portada(unittest.TestCase):
    def test_no_copia(self):
        p = {"streams": [{"index": 3, "codec_type": "video", "codec_name": "png", "disposition": {"attached_pic": 1}}]}
        with mock.patch.object(e, "run") as r:
            r.return_value = mock.Mock(returncode=1)
            e.sacar_portadas("a.mkv", p, "/tmp")
        self.assertNotIn("copy", r.call_args[0][0])

    def test_primero_mkvextract(self):
        p = {"streams": [{"index": 3, "codec_type": "video", "codec_name": "mjpeg", "disposition": {"attached_pic": 1}}]}
        with mock.patch.object(e, "run") as r, mock.patch.object(e, "extraer_adjunto") as x:
            r.return_value = mock.Mock(returncode=1)
            e.sacar_portadas("a.mkv", p, "/tmp/no-existe")
        self.assertEqual(x.call_args[0][:2], ("a.mkv", "cover.jpg"))

    def test_sin_tiempo_se_sigue_sin_caratula(self):
        """Se armó el Belén (4 carátulas, 46 GB por la red): el plazo agotado tiraba la conversión entera."""
        p = {"streams": [{"index": i, "codec_type": "video", "codec_name": "mjpeg", "disposition": {"attached_pic": 1}} for i in (3, 4)]}
        with mock.patch.object(e, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 300)) as r, \
                mock.patch.object(e, "extraer_adjunto", side_effect=RuntimeError):
            self.assertEqual(e.sacar_portadas("a.mkv", p, "/tmp/no-existe"), [])
        self.assertEqual(r.call_count, 1)                  # tras el primer plazo agotado no se prueba con las demás

    @unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
    def test_real_mkv_con_portada(self):
        d = tempfile.mkdtemp()
        img, mkv = os.path.join(d, "cover.jpg"), os.path.join(d, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", img], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=2:s=320x240", "-attach", img,
                        "-metadata:s:t", "mimetype=image/jpeg", "-metadata:s:t", "filename=cover.jpg", "-c:v", "libx264", mkv], check=True)
        sal = e.sacar_portadas(mkv, e.probe(mkv), d)
        self.assertEqual(len(sal), 1)
        self.assertGreater(os.path.getsize(sal[0]["ruta"]), 0)
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
