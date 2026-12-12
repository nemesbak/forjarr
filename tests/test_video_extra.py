"""Bandas negras, HDR a SDR, carátula en MKV y subtítulos a .srt aparte."""
import os
import shutil
import subprocess
import tempfile
import unittest

from forjarr import encoders as e
from forjarr import pasos

subtitulos = pasos.subtitulos

HAY_FFMPEG = shutil.which("ffmpeg") is not None


def probe(hdr=False, portada=False, subs=()):
    v = {"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080}
    if hdr:
        v["color_transfer"] = "smpte2084"
    st = [v, {"index": 1, "codec_type": "audio", "codec_name": "eac3", "channels": 6, "tags": {"language": "spa"}}]
    for i, c in enumerate(subs):
        st.append({"index": 2 + i, "codec_type": "subtitle", "codec_name": c, "tags": {"language": "spa"}})
    if portada:
        st.append({"index": 9, "codec_type": "video", "codec_name": "png", "disposition": {"attached_pic": 1}})
    return {"format": {"duration": "600", "size": "1000000", "bit_rate": "1000"}, "streams": st}


class Video(unittest.TestCase):
    def test_mp4_con_caratula_el_nivel_hevc_solo_al_video(self):
        """Las opciones HEVC se aplicaban también a la carátula PNG/JPG y ffmpeg fallaba (revisión 2026-12-12)."""
        cmd = e.comando("a.mp4", "b.mp4", probe(portada=True), "hevc", "nvenc", {"contenedor": "mp4"}, "p")[0]
        self.assertNotIn("-level", cmd)
        self.assertIn("-level:v:0", cmd)

    def test_sdr_solo_si_hay_hdr_y_con_color_bt709(self):
        prf = {"contenedor": "mkv", "extras": [{"id": "sdr", "metodo": "mobius"}]}
        vf, va = e.video_args("hevc", "cpu", prf, e.resumen(probe(hdr=True)))
        self.assertIn("tonemap=tonemap=mobius", vf[1])
        self.assertIn("bt709", va)
        self.assertNotIn("bt2020", va)
        vf, va = e.video_args("hevc", "cpu", prf, e.resumen(probe()))
        self.assertNotIn("tonemap", " ".join(vf))

    def test_sin_paso_sdr_el_hdr_se_conserva(self):
        vf, va = e.video_args("hevc", "cpu", {"contenedor": "mkv"}, e.resumen(probe(hdr=True)))
        self.assertIn("bt2020", va)

    def test_recorte_va_antes_del_formato_y_la_referencia_igual(self):
        prf = {"extras": [{"id": "recortar"}], "_recorte": "crop=1920:800:0:140"}
        vf, _ = e.video_args("hevc", "cpu", prf, e.resumen(probe()))
        self.assertTrue(vf[1].startswith("crop=1920:800:0:140,"))
        f, w, h = e.ajuste_referencia(prf, e.resumen(probe()))
        self.assertEqual((f, w, h), ("crop=1920:800:0:140,", 1920, 800))

    def test_recorte_vacio_no_deja_filtro(self):
        vf, _ = e.video_args("hevc", "cpu", {"extras": [{"id": "recortar"}], "_recorte": ""}, e.resumen(probe()))
        self.assertNotIn("crop", " ".join(vf))
        self.assertEqual(e.ajuste_referencia({"extras": [{"id": "recortar"}]}, e.resumen(probe()))[0], "")

    def test_caratula_mkv_vuelve_como_adjunto(self):
        p = probe(portada=True)
        p["streams"].append({"index": 10, "codec_type": "attachment", "codec_name": "ttf"})
        p["_portadas"] = [{"ruta": "/tmp/c.png", "mime": "image/png", "nombre": "cover.png"}]
        cmd = e.comando("a.mkv", "b.mkv", p, "hevc", "cpu", {"contenedor": "mkv"}, "-")[0]
        i = cmd.index("-attach")
        self.assertEqual(cmd[i + 1:i + 7], ["/tmp/c.png", "-metadata:s:t:1", "mimetype=image/png", "-metadata:s:t:1",
                                            "filename=cover.png", cmd[i + 6]])
        self.assertNotIn("0:9", cmd)                 # no como 2.ª pista de vídeo


class Subtitulos(unittest.TestCase):
    def test_quitar_texto_del_video(self):
        subs = probe(subs=("subrip", "hdmv_pgs_subtitle", "ass"))["streams"][2:]
        self.assertEqual([s["codec_name"] for s in subtitulos._sin_texto(subs, {"quitar": True}, {})], ["hdmv_pgs_subtitle"])
        self.assertEqual(len(subtitulos._sin_texto(subs, {"quitar": False}, {})), 3)

    def test_etapa_archivo_registrada(self):
        self.assertIn("archivo", pasos.ETAPAS)
        self.assertEqual(len(pasos.activos({"extras": [{"id": "subs_extraer"}]}, "archivo")), 1)


@unittest.skipUnless(HAY_FFMPEG, "sin ffmpeg")
class ConFfmpeg(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def ff(self, *a):
        subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True, capture_output=True)

    def test_detecta_bandas_negras(self):
        f = os.path.join(self.d, "b.mkv")
        self.ff("-f", "lavfi", "-i", "testsrc2=s=640x272:d=8:r=10", "-vf", "pad=640:360:0:44", "-c:v", "libx264",
                "-preset", "ultrafast", f)
        r = e.detectar_bandas(f, 8, 640, 360)
        self.assertTrue(r.startswith("crop=640:27"), r)
        g = os.path.join(self.d, "s.mkv")
        self.ff("-f", "lavfi", "-i", "testsrc2=s=640x360:d=8:r=10", "-c:v", "libx264", "-preset", "ultrafast", g)
        self.assertEqual(e.detectar_bandas(g, 8, 640, 360), "")

    def test_extrae_srt_sin_pisar(self):
        srt = os.path.join(self.d, "a.srt")
        with open(srt, "w", encoding="utf-8") as fh:
            fh.write("1\n00:00:00,500 --> 00:00:01,500\nHola\n")
        viejo = os.path.join(self.d, "Peli x264.mkv")
        self.ff("-f", "lavfi", "-i", "testsrc2=s=160x90:d=2:r=10", "-i", srt, "-map", "0", "-map", "1", "-c:v", "libx264",
                "-preset", "ultrafast", "-metadata:s:s:0", "language=spa", viejo)
        nuevo = os.path.join(self.d, "Peli h265.mkv")
        open(os.path.join(self.d, "Peli h265.spa.srt"), "w").close()      # ya hay uno: no se pisa
        hechos = subtitulos._extraer({}, {"viejo": viejo, "nuevo": nuevo})
        self.assertEqual([os.path.basename(x) for x in hechos], ["Peli h265.spa.2.srt"])
        with open(hechos[0], encoding="utf-8") as fh:
            self.assertIn("Hola", fh.read())

    def test_saca_la_caratula(self):
        img = os.path.join(self.d, "c.png")
        self.ff("-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", img)
        f = os.path.join(self.d, "v.mkv")
        self.ff("-f", "lavfi", "-i", "testsrc2=s=160x90:d=1:r=10", "-c:v", "libx264", "-preset", "ultrafast",
                "-attach", img, "-metadata:s:t:0", "mimetype=image/png", "-metadata:s:t:0", "filename=cover.png", f)
        p = e.probe(f)
        out = e.sacar_portadas(f, p, self.d)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["nombre"], "cover.png")
        o = os.path.join(self.d, "o.mkv")
        p["_portadas"] = out
        cmd = e.comando(f, o, p, "hevc", "cpu", {"contenedor": "mkv"}, os.path.join(self.d, "pr"))[0]
        subprocess.run(cmd, check=True, capture_output=True)
        q = e.probe(o)
        self.assertTrue(any((s.get("disposition") or {}).get("attached_pic") for s in q["streams"]))
        self.assertEqual(sum(1 for s in q["streams"] if s.get("codec_type") == "video"), 2)


if __name__ == "__main__":
    unittest.main()


class Decidir(unittest.TestCase):
    def test_hevc_hdr_con_paso_sdr_no_se_ignora(self):
        from unittest import mock

        from forjarr import server
        mock.patch.object(server, "L", lambda: "es").start()
        self.addCleanup(mock.patch.stopall)
        bib = {"filtros": "[]"}
        inf = e.resumen(probe(hdr=True))
        inf["codec"] = "hevc"
        prf = {"codec": "hevc", "contenedor": "mkv"}
        self.assertEqual(server.decidir(bib, "/x/a.mkv", inf, prf)[0], "ignorado")
        prf["extras"] = [{"id": "sdr"}]
        self.assertNotEqual(server.decidir(bib, "/x/a.mkv", inf, prf)[0], "ignorado")


class NombreSdr(unittest.TestCase):
    def test_quita_marcas_hdr_y_no_toca_otras_palabras(self):
        self.assertEqual(e.sin_hdr("HP (2005) - [Bluray-2160p][DV HDR10][TrueHD Atmos 7.1][h265]-HDR10.mkv"),
                         "HP (2005) - [Bluray-2160p][TrueHD Atmos 7.1][h265].mkv")
        self.assertEqual(e.sin_hdr("Serie S01E01 2160p DV HDR10+ h265-GRP.mkv"), "Serie S01E01 2160p h265-GRP.mkv")
        self.assertEqual(e.sin_hdr("Hdrman (2020) [HDTV].mkv"), "Hdrman (2020) [HDTV].mkv")
