"""«Sin recodificar», contenedores y pasos de subtítulos."""
import os
import shutil
import subprocess
import tempfile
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

    def test_anadir_ac3_51_de_un_estereo_no_inventa_canales(self):
        """DVD con castellano en AC3 estéreo: se añadía un «AC3 5.1» sacado del estéreo (prueba en Odin, 2026-12-12).
        Nunca más canales que el original: si ya hay un AC3 con todos los que tiene, no se añade nada."""
        x = {"id": "audio_anadir", "idioma": "es", "criterio": "mejor", "formatos": [], "a": "ac3", "canales": "6", "si_falta": True}
        est = dict(P, streams=[V, A(1, "ac3", "eng", 1, 2), A(2, "ac3", "spa", 0, 2)])
        self.assertFalse(e.remux_cambia(est, prf(x), "/x/a.mkv"))
        aac = dict(P, streams=[V, A(1, "aac", "spa", 1, 2)])        # estéreo AAC: se añade AC3, pero estéreo
        c = e.comando("a.mkv", "b.mkv", aac, "copiar", "cpu", prf(x), "x")[0]
        self.assertEqual(c[c.index("-ac:a:1") + 1], "2")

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


class Caratula(unittest.TestCase):
    def test_caratula_se_copia_y_sigue_siendo_caratula(self):
        from forjarr import encoders
        p = {"format": {"duration": "60", "size": "1000", "bit_rate": "1000"}, "streams": [
            {"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080},
            {"index": 1, "codec_type": "audio", "codec_name": "eac3", "channels": 6, "tags": {"language": "spa"}},
            {"index": 2, "codec_type": "video", "codec_name": "png", "disposition": {"attached_pic": 1}}]}
        mkv = encoders.comando("a.mkv", "b.mkv", p, "hevc", "cpu", {"contenedor": "mkv"}, "-")[0]
        self.assertNotIn("0:2", mkv)          # en MKV sería una 2.ª pista de vídeo
        cmd, _, _ = encoders.comando("a.mkv", "b.mp4", p, "hevc", "cpu", {"contenedor": "mp4"}, "-")
        self.assertIn("0:2", cmd)
        self.assertNotIn("-vf", cmd)
        i = cmd.index("-c:v:1")
        self.assertEqual(cmd[i + 1], "copy")
        self.assertIn("attached_pic", cmd)
        self.assertEqual(cmd[cmd.index("-c:v:0") + 1], "libx265")
        self.assertNotIn("-tag:v", cmd)              # hvc1 solo para el vídeo: en la carátula rompe el MP4
        self.assertIn("-tag:v:0", cmd)


class Registro(unittest.TestCase):
    def test_conexion_cortada_no_ensucia_el_registro(self):
        import io
        import sys
        from forjarr import server
        s = server.Servidor.__new__(server.Servidor)
        err, sys.stderr = sys.stderr, io.StringIO()
        try:
            try:
                raise ConnectionResetError(104, "reset")
            except ConnectionResetError:
                s.handle_error(None, ("1.2.3.4", 1))
            self.assertEqual(sys.stderr.getvalue(), "")
        finally:
            sys.stderr = err


class Estadisticas(unittest.TestCase):
    """Un HEVC de 1,6 Mbps seguía diciendo BPS=8205855 (el del H.264 original): Emby enseñaba el bitrate viejo."""
    TAGS = {"language": "eng", "BPS": "8205855", "NUMBER_OF_BYTES": "2810587710", "BPS-eng": "1", "_STATISTICS_WRITING_APP": "mkvmerge"}

    def p(self):
        return {"streams": [dict(V, codec_name="h264", tags=dict(self.TAGS)), dict(A(1, "truehd", "eng", 1, 8), tags=dict(self.TAGS))],
                "format": {"duration": "60"}}

    def quitadas(self, c):
        return {(c[i - 1], c[i]) for i, x in enumerate(c) if x.endswith("=") and c[i - 1].startswith("-metadata:s:")}

    def test_recodificar_quita_las_del_video(self):
        c = e.comando("a.mkv", "b.mkv", self.p(), "hevc", "cpu", {"contenedor": "mkv", "audio": "copiar"}, "-")[0]
        q = self.quitadas(c)
        for k in ("BPS", "NUMBER_OF_BYTES", "BPS-eng", "_STATISTICS_WRITING_APP"):
            self.assertIn(("-metadata:s:v:0", k + "="), q)
        self.assertNotIn(("-metadata:s:v:0", "language="), q)
        self.assertFalse([x for x in q if x[0].startswith("-metadata:s:a")])     # audio copiado: sus datos siguen valiendo

    def test_audio_convertido_tambien(self):
        c = e.comando("a.mkv", "b.mkv", self.p(), "hevc", "cpu", {"contenedor": "mkv", "audio": "aac"}, "-")[0]
        self.assertIn(("-metadata:s:a:0", "BPS="), self.quitadas(c))

    def test_sin_recodificar_no_toca_el_video(self):
        c = e.comando("a.mkv", "b.mkv", self.p(), "copiar", "cpu", prf(), "-")[0]
        self.assertNotIn(("-metadata:s:v:0", "BPS="), self.quitadas(c))


class SinIdioma(unittest.TestCase):
    def test_und_pasa_a_castellano(self):
        p = {"streams": [V, A(1, "ac3", "und", 1), A(2, "ac3", "eng"), dict(S(3, "subrip", ""), tags={})], "format": {"duration": "60"}}
        c = e.comando("a.mkv", "b.mkv", p, "copiar", "cpu", prf({"id": "idioma_sin", "idioma": "es", "subs": True}), "x")[0]
        self.assertIn("-metadata:s:a:0", c)
        self.assertEqual(c[c.index("-metadata:s:a:0") + 1], "language=spa")
        self.assertNotIn("-metadata:s:a:1", c)                    # la inglesa ya tenía idioma
        self.assertEqual(c[c.index("-metadata:s:s:0") + 1], "language=spa")


class AdjuntoYPistaAnadida(unittest.TestCase):
    """Anime con fuente adjunta + «añadir AC3»: ffmpeg 8 fallaba («Received a packet for an attachment stream»)
    porque los adjuntos iban mapeados antes que la pista añadida (pruebas en Odin, 2026-12-12)."""

    def test_adjuntos_al_final(self):
        p = {"format": {"duration": "60"}, "streams": [
            {"index": 0, "codec_type": "video", "codec_name": "h264", "width": 640, "height": 360},
            {"index": 1, "codec_type": "audio", "codec_name": "flac", "channels": 2, "tags": {"language": "spa"}},
            {"index": 2, "codec_type": "attachment", "codec_name": "ttf"}]}
        prf = {"codec": "hevc", "extras": [{"id": "audio_anadir", "a": "ac3", "canales": "6", "criterio": "es"}]}
        cmd = e.comando("a.mkv", "b.mkv", p, "hevc", "cpu", prf, "p")[0]
        maps = [cmd[i + 1] for i, x in enumerate(cmd) if x == "-map"]
        self.assertEqual(maps[-1], "0:t?")
        self.assertGreater(maps.count("0:1"), 1)          # la pista añadida sí está

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "sin ffmpeg")
    def test_con_ffmpeg(self):
        e.ffmpeg_bin = _bin                               # este módulo lo cambia por «ffmpeg» para todo lo demás
        self.addCleanup(setattr, e, "ffmpeg_bin", lambda *a: "ffmpeg")
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        font = os.path.join(d, "f.ttf")
        with open(font, "wb") as fh:
            fh.write(b"\0\1\0\0" + b"\0" * 60)
        src = os.path.join(d, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x90:d=2:r=10", "-f", "lavfi",
                        "-i", "sine=d=2", "-attach", font, "-metadata:s:t:0", "mimetype=application/x-truetype-font",
                        "-map", "0", "-map", "1", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "flac",
                        "-metadata:s:a:0", "language=spa", src], check=True, capture_output=True)
        p = e.probe(src)
        prf = {"codec": "hevc", "extras": [{"id": "audio_anadir", "a": "ac3", "canales": "2", "criterio": "es"}]}
        out = os.path.join(d, "b.mkv")
        cmd = e.comando(src, out, p, "hevc", "cpu", prf, os.path.join(d, "pr"))[0]
        cmd = ["ultrafast" if x == "medium" else x for x in cmd]
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        tipos = [s["codec_type"] for s in e.probe(out)["streams"]]
        self.assertEqual(tipos.count("audio"), 2)
        self.assertEqual(tipos.count("attachment"), 1)


class NombreAudio(unittest.TestCase):
    def test_mono_es_1_0(self):
        """Del FLAC mono del anime salía «AC3 1» (pruebas en Odin, 2026-12-12)."""
        self.assertEqual(e.nombre_audio({"a": "ac3", "canales": "1"}, {"channels": 1}), "AC3 1.0")
        self.assertEqual(e.nombre_audio({"a": "eac3", "canales": "6"}, {"channels": 6}), "E-AC3 5.1")
