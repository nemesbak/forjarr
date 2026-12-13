"""Dolby Vision y HDR10+: conservarlos al convertir (forjarr/dovi.py, en el servidor antes de cambiar el original)."""

import os
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock as mock

from forjarr import dovi
from forjarr import encoders as e

V = {
    "index": 0,
    "codec_type": "video",
    "codec_name": "hevc",
    "width": 3840,
    "height": 2160,
    "color_transfer": "smpte2084",
    "side_data_list": [{"side_data_type": "DOVI configuration record", "dv_profile": 7}],
}
P = {"streams": [V, {"index": 1, "codec_type": "audio", "codec_name": "truehd", "channels": 8}], "format": {"duration": "60"}}


class Opcion(unittest.TestCase):
    def test_quien_lo_conserva(self):
        self.assertFalse(e.conserva_dv({"codec": "hevc"}))  # por defecto se quita
        self.assertTrue(e.conserva_dv({"codec": "hevc", "dolby_vision": "conservar"}))
        self.assertFalse(e.conserva_dv({"codec": "hevc", "contenedor": "mp4", "dolby_vision": "conservar"}))
        self.assertTrue(e.conserva_dv({"codec": "av1", "dolby_vision": "conservar"}))
        self.assertFalse(e.conserva_dv({"codec": "h264", "dolby_vision": "conservar"}))

    def test_svt_av1_lo_pasa_solo_si_se_pide(self):
        info = e.resumen(P)
        _, a = e.video_args("av1", "cpu", {"codec": "av1"}, info)
        self.assertEqual(a[a.index("-dolbyvision") + 1], "0")
        _, a = e.video_args("av1", "cpu", {"codec": "av1", "dolby_vision": "conservar"}, info)
        self.assertEqual(a[a.index("-dolbyvision") + 1], "1")

    def test_perfil_5_solo_se_salta_si_se_quita(self):
        from forjarr import server

        mock.patch.object(server, "L", lambda: "es").start()
        self.addCleanup(mock.patch.stopall)
        inf = dict(e.resumen(P), codec="h264", dv_perfil=5)
        self.assertEqual(server.decidir({"filtros": "[]"}, "/x/a.mkv", inf, {"codec": "hevc"})[0], "saltado")
        self.assertNotEqual(
            server.decidir({"filtros": "[]"}, "/x/a.mkv", inf, {"codec": "hevc", "dolby_vision": "conservar"})[0], "saltado"
        )

    def test_modo_rpu(self):
        self.assertEqual(dovi.modo_rpu(7), 2)  # 7 → 8.1 (sin la capa de mejora)
        self.assertEqual(dovi.modo_rpu(8), 2)
        self.assertEqual(dovi.modo_rpu(5), 0)  # el 5 no tiene HDR10 debajo: sigue 5


class Poner(unittest.TestCase):
    def test_no_hace_nada_si_no_toca(self):
        with mock.patch.object(dovi, "meter") as m:
            self.assertEqual(dovi.poner("/a.mkv", "/b.mkv", {"dv": True}, {"codec": "hevc"}), [])  # se quita
            self.assertEqual(dovi.poner("/a.mkv", "/b.mkv", {"dv": True}, {"codec": "av1", "dolby_vision": "conservar"}), [])
            self.assertEqual(
                dovi.poner("/a.mkv", "/b.mkv", {"dv": True}, {"codec": "hevc", "contenedor": "mp4", "dolby_vision": "conservar"}), []
            )
            self.assertEqual(dovi.poner("/a.mkv", "/b.mkv", {"dv": False}, {"codec": "hevc", "dolby_vision": "conservar"}), [])
        m.assert_not_called()

    def test_el_nuevo_es_el_part_del_servidor(self):
        """El servidor pasa «.forjarr-N.part»: por mirar la extensión no se metía nada (pruebas en Odin, Mario P7)."""
        with (
            mock.patch.object(dovi, "sacar_rpu"),
            mock.patch.object(dovi, "perfil_rpu", return_value=8),
            mock.patch.object(dovi, "meter") as m,
        ):
            hecho = dovi.poner(
                "/a.mkv", "/d/.forjarr-20.part", {"dv": True, "dv_perfil": 7}, {"codec": "hevc", "dolby_vision": "conservar"}
            )
        self.assertEqual(hecho, ["Dolby Vision 8"])
        m.assert_called_once()

    def test_fotogramas_iniciales_sin_descodificar_se_quitan_del_rpu(self):
        """Original que empieza en un CRA con 2 RASL: 5779 RPU y 5777 fotogramas convertidos (Mario P7, Odin)."""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        nuevo = os.path.join(d, "b.mkv")
        open(nuevo, "w").close()
        cuentas = iter([5779, 5777])
        with (
            mock.patch.object(dovi, "fotogramas", return_value=5777),
            mock.patch.object(dovi, "_a_hevc"),
            mock.patch.object(dovi, "fotogramas_rpu", side_effect=lambda r: next(cuentas)),
            mock.patch.object(dovi, "iniciales_perdidos", return_value=2),
            mock.patch.object(dovi, "cuadrar_rpu") as cuadrar,
            mock.patch.object(dovi, "_run"),
            mock.patch.object(dovi, "fps_de", return_value="24/1"), mock.patch.object(dovi, "sin_video_principal", return_value=["-D"]),
            mock.patch.object(dovi, "herramienta"),
            mock.patch.object(dovi, "comprobar"),
            mock.patch.object(dovi.os, "replace"),
        ):
            dovi.meter(nuevo, rpu=os.path.join(d, "r.bin"), original="/a.mkv")
        self.assertEqual(cuadrar.call_args[0][1], 2)

    def test_si_no_son_los_iniciales_falla(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        nuevo = os.path.join(d, "b.mkv")
        open(nuevo, "w").close()
        with (
            mock.patch.object(dovi, "fotogramas", return_value=5777),
            mock.patch.object(dovi, "_a_hevc"),
            mock.patch.object(dovi, "fotogramas_rpu", return_value=5779),
            mock.patch.object(dovi, "iniciales_perdidos", return_value=0),
            mock.patch.object(dovi, "cuadrar_rpu") as c,
            self.assertRaises(RuntimeError),
        ):
            dovi.meter(nuevo, rpu=os.path.join(d, "r.bin"), original="/a.mkv")
        c.assert_not_called()

    def test_fotogramas_distintos_no_se_toca_el_nuevo(self):
        d = tempfile.mkdtemp()
        nuevo = os.path.join(d, "b.mkv")
        open(nuevo, "w").close()
        with (
            mock.patch.object(dovi, "fotogramas", return_value=100),
            mock.patch.object(dovi, "_a_hevc"),
            mock.patch.object(dovi, "fotogramas_rpu", return_value=99),
            self.assertRaises(RuntimeError),
        ):
            dovi.meter(nuevo, rpu=os.path.join(d, "r.bin"))
        self.assertEqual(os.listdir(d), ["b.mkv"])  # ni temporales ni nada cambiado
        shutil.rmtree(d)


class CambiarSiFalla(unittest.TestCase):
    def test_si_no_se_puede_meter_el_original_se_queda(self):
        from forjarr import server

        d = tempfile.mkdtemp()
        viejo, parte = os.path.join(d, "a DV.mkv"), os.path.join(d, ".forjarr-1.part")
        for f in (viejo, parte):
            with open(f, "w") as fh:
                fh.write(f)
        fila = {"ruta": viejo, "perfil": 1, "bib": "b", "info": '{"dv": true, "dv_perfil": 8}', "dur": 60}
        c = mock.Mock()
        c.execute.return_value.fetchone.return_value = fila
        with (
            mock.patch.object(server, "db", return_value=c),
            mock.patch.object(server, "perfil", return_value={"codec": "hevc", "dolby_vision": "conservar", "conservar_nombre": True}),
            mock.patch.object(server, "activos", return_value=[]),
            mock.patch.object(server, "fotogramas"),
            mock.patch.object(server.dovi, "poner", side_effect=RuntimeError("Dolby Vision: 10 vs 9")),
            mock.patch.object(server.cola, "marcar") as marcar,
            mock.patch.object(server, "evento"),
            mock.patch.object(server, "L", return_value="es"),
        ):
            server.cambiar(1, parte, {"id": "x", "nombre": "x"}, {})
        self.assertTrue(os.path.exists(viejo))
        self.assertFalse(os.path.exists(parte))
        self.assertEqual(marcar.call_args[0][1], "error")
        shutil.rmtree(d)


@unittest.skipIf(dovi.faltan() or not shutil.which("ffmpeg") or os.name == "nt", "sin dovi_tool/mkvmerge/ffmpeg")
class Real(unittest.TestCase):
    """Con las herramientas de verdad (en la imagen Docker): un HEVC sin DV recibe el RPU de otro y queda perfil 8."""

    def test_mete_el_rpu(self):
        d = tempfile.mkdtemp()
        ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True, capture_output=True)
        a = os.path.join(d, "a.mkv")
        ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=2", "-c:v", "libx265", "-x265-params", "log-level=error", a)
        rpu = os.path.join(d, "r.bin")
        subprocess.run(
            [dovi.herramienta("dovi_tool"), "generate", "-j", "/dev/stdin", "-o", rpu],
            input='{"cm_version":"V40","length":48,"level6":{"max_display_mastering_luminance":1000,'
            '"min_display_mastering_luminance":1,"max_content_light_level":1000,'
            '"max_frame_average_light_level":400}}',
            text=True,
            check=True,
            capture_output=True,
        )
        dovi.meter(a, rpu=rpu)
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream_side_data=dv_profile", "-of", "csv=p=0", a],
            capture_output=True,
            text=True,
        )
        self.assertIn("8", r.stdout)
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()


class AccionesFicha(unittest.TestCase):
    """Acciones de la ficha: Dolby Vision 7 → 8.1 y copiar HDR10+/DV de otro archivo, en el sitio y sin recodificar."""

    def test_81_solo_perfil_7_en_mkv_hevc(self):
        for info, ruta in (({"codec": "hevc", "dv_perfil": 8}, "a.mkv"), ({"codec": "hevc", "dv_perfil": 7}, "a.mp4"),
                           ({"codec": "av1", "dv_perfil": 7}, "a.mkv")):
            with self.assertRaises(ValueError):
                dovi.a_81(ruta, info)

    def test_81_convierte_descartando_la_capa_de_mejora(self):
        cmds = []
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "p.mkv")
            open(ruta, "wb").close()
            with mock.patch.object(dovi, "_run", side_effect=lambda c, **k: cmds.append(c)), \
                    mock.patch.object(dovi, "herramienta", side_effect=lambda n, **k: n), \
                    mock.patch.object(dovi, "fotogramas", return_value=10), mock.patch.object(dovi, "fps_de", return_value="24/1"), mock.patch.object(dovi, "sin_video_principal", return_value=["-D"]), \
                    mock.patch.object(dovi, "comprobar"), mock.patch.object(dovi, "perfil_dv_de", return_value=8), \
                    mock.patch.object(dovi.os, "replace") as rep:
                dovi.a_81(ruta, {"codec": "hevc", "dv_perfil": 7})
            conv = next(c for c in cmds if c[0] == "dovi_tool")
            self.assertEqual(conv[1:5], ["-m", "2", "convert", "--discard"])
            self.assertEqual(rep.call_args[0][1], ruta)

    def test_81_no_sustituye_si_no_queda_en_8(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "p.mkv")
            open(ruta, "wb").close()
            with mock.patch.object(dovi, "_run"), mock.patch.object(dovi, "herramienta", side_effect=lambda n, **k: n), \
                    mock.patch.object(dovi, "fotogramas", return_value=10), mock.patch.object(dovi, "fps_de", return_value="24/1"), mock.patch.object(dovi, "sin_video_principal", return_value=["-D"]), \
                    mock.patch.object(dovi, "comprobar"), mock.patch.object(dovi, "perfil_dv_de", return_value=7), \
                    mock.patch.object(dovi.os, "replace") as rep:
                with self.assertRaises(RuntimeError):
                    dovi.a_81(ruta, {"codec": "hevc", "dv_perfil": 7})
            rep.assert_not_called()

    def test_copiar_pide_destino_hevc_mkv_y_algo_que_copiar(self):
        with self.assertRaises(ValueError):
            dovi.copiar("f.mkv", "d.mkv", {"dv": True}, {"codec": "av1"})
        with self.assertRaises(ValueError):
            dovi.copiar("f.mkv", "d.mkv", {"dv": False, "hdr": False}, {"codec": "hevc"})

    def test_copiar_recorta_si_el_destino_no_tiene_bandas(self):
        with mock.patch.object(dovi, "sacar_rpu") as sr, mock.patch.object(dovi, "perfil_rpu", return_value=8), \
                mock.patch.object(dovi, "meter") as me:
            hecho = dovi.copiar("f.mkv", "/x/d.mkv", {"dv": True, "dv_perfil": 7, "height": 2160},
                                {"codec": "hevc", "height": 1600}, hdr10plus=False)
        self.assertTrue(sr.call_args.kwargs["recorte"])
        self.assertEqual(me.call_args.kwargs["original"], "f.mkv")
        self.assertEqual(hecho, ["Dolby Vision 8"])


class ElegirOrigen(unittest.TestCase):
    def test_explorar_lista_videos_si_se_piden(self):
        from forjarr.server import H
        with tempfile.TemporaryDirectory() as d:
            for n in ("a.mkv", "b.txt", ".forjarr-x.mkv", "c.MP4"):
                open(os.path.join(d, n), "w").close()
            os.mkdir(os.path.join(d, "sub"))
            self.assertNotIn("archivos", H._explorar(None, d))
            r = H._explorar(None, d, True)
        self.assertEqual((r["dirs"], r["archivos"]), (["sub"], ["a.mkv", "c.MP4"]))


class SinVideoPrincipal(unittest.TestCase):
    def test_conserva_otras_pistas_de_video(self):
        """Zootopia+ con la carátula como pista de vídeo: con -D se perdía y fallaba (2026-12-13)."""
        pistas = [{"id": 0, "type": "video"}, {"id": 1, "type": "audio"}, {"id": 6, "type": "video"}]
        self.assertEqual(dovi.opciones_sin_principal(pistas), ["-d", "6"])
        self.assertEqual(dovi.opciones_sin_principal(pistas[:2]), ["-D"])
