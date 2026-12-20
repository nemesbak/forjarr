"""Un 4K que llega ya en AV1 y solo con DTS se ignoraba («ya está en AV1») y se quedaba sin el AC3 del perfil (2026-12-20)."""
import copy
import os
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock as mock

from forjarr import encoders as e
from forjarr import server

ANADIR = {"id": "audio_anadir", "on": True, "idioma": "es", "criterio": "mejor", "formatos": [], "a": "ac3", "canales": "6", "si_falta": True}
PRF = {"codec": "av1", "contenedor": "mkv", "audio": "copiar", "conservar_nombre": False, "completar_audio": True, "idiomas_audio": "es",
       "extras": [ANADIR, {"id": "hdr10plus", "on": True}, {"id": "audio_quitar", "on": True, "formatos": ["dts"]}]}
V = {"index": 0, "codec_type": "video", "codec_name": "av1", "width": 3840, "height": 2160}


def A(i, c, l, ch=6):
    return {"index": i, "codec_type": "audio", "codec_name": c, "channels": ch, "tags": {"language": l}, "disposition": {"default": i == 1}}


def decidir(audios, ruta="/x/a.mkv", v=V, **cambios):
    p = {"streams": [v] + audios, "format": {"duration": "60"}}
    inf = dict(e.resumen(p, 10**9), size=10**9)
    with mock.patch.object(server, "t", side_effect=lambda k, *a, **kw: k), mock.patch.object(server, "L", return_value="es"), \
            mock.patch.object(e, "ffmpeg_bin", lambda *a: "ffmpeg"):
        return server.decidir({"filtros": "[]"}, ruta, inf, dict(PRF, **cambios), p) + (bool(inf.get("solo_audio")),)


class Completar(unittest.TestCase):
    def test_av1_solo_dts_se_completa(self):
        self.assertEqual(decidir([A(1, "dts", "spa"), A(2, "ac3", "eng")]), ("pendiente", None, True))

    def test_lo_que_ya_lo_tiene_se_ignora(self):
        self.assertEqual(decidir([A(1, "dts", "spa"), A(2, "ac3", "spa")]), ("ignorado", "motivo.ya_esta", False))

    def test_apagado_por_defecto(self):
        self.assertEqual(decidir([A(1, "dts", "spa")], completar_audio=False), ("ignorado", "motivo.ya_esta", False))

    def test_sin_el_idioma_no_hay_de_donde_sacarla(self):
        self.assertEqual(decidir([A(1, "dts", "jpn")])[0], "ignorado")

    def test_solo_mkv(self):
        self.assertEqual(decidir([A(1, "aac", "spa")], ruta="/x/a.mp4")[0], "ignorado")

    def test_lo_que_hay_que_convertir_se_convierte_entero(self):
        self.assertEqual(decidir([A(1, "dts", "spa")], v=dict(V, codec_name="hevc")), ("pendiente", None, False))

    def test_enlazado_espera(self):
        with mock.patch.object(server.os, "stat", return_value=mock.Mock(st_nlink=2)):
            self.assertEqual(decidir([A(1, "dts", "spa")], condiciones={"saltar_enlazados": True}), ("ignorado", "motivo.cond_enlazado", False))

    def test_el_perfil_reducido_no_toca_nada_mas(self):
        antes = copy.deepcopy(PRF)
        p = server.perfil_solo_audio(PRF)
        self.assertEqual(PRF, antes)
        self.assertEqual((p["codec"], p["extras"], p["idiomas_audio"], p["conservar_nombre"]), ("copiar", [ANADIR], "", True))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "sin ffmpeg")
class DeVerdad(unittest.TestCase):
    def test_video_identico_y_una_pista_mas(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        a, b = os.path.join(d, "a.mkv"), os.path.join(d, "b.mkv")
        with mock.patch.object(e, "ffmpeg_bin", lambda n="ffmpeg", *x: n):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=2:s=320x180", "-f", "lavfi", "-i", "anoisesrc=d=2", "-c:v", "mpeg4",
                            "-c:a", "flac", "-ac", "6", "-metadata:s:a:0", "language=spa", a], check=True)
            cmd, _, n = e.comando(a, b, e.probe(a), "copiar", "cpu", server.perfil_solo_audio(PRF), os.path.join(d, "prog"))
            subprocess.run(cmd, check=True)
            self.assertEqual(n, 2)
            self.assertFalse(server.falta_audio(b, PRF))      # ya completo: no vuelve a la cola
        md5 = [subprocess.run(["ffmpeg", "-v", "error", "-i", x, "-map", "0:v", "-c", "copy", "-f", "md5", "-"], capture_output=True, text=True).stdout for x in (a, b)]
        self.assertEqual(md5[0], md5[1])


if __name__ == "__main__":
    unittest.main()
