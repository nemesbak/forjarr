"""Paso «Conservar HDR10+»: sacar los SEI T.35 de un HEVC y meterlos como OBU de metadatos en un AV1 (sin ffmpeg)."""
import io
import unittest
from unittest import mock

from forjarr.pasos import hdr10plus as h

HP = b"\xb5\x00\x3c\x00\x01\x04\x00\x00\x03\x07"     # payload HDR10+ de juguete (con un 00 00 03 que no es EPB en crudo)


def _con_epb(b):
    out, ceros = bytearray(), 0
    for x in b:
        if ceros >= 2 and x <= 3:
            out.append(3)
            ceros = 0
        out.append(x)
        ceros = ceros + 1 if x == 0 else 0
    return bytes(out)


def sei_hdr10p(payload):
    """NAL SEI prefijo (sin start code) con un user_data_registered_itu_t_t35 (tipo 4)."""
    cuerpo = bytes([4, len(payload)]) + payload + b"\x80"
    return b"\x4e\x01" + _con_epb(cuerpo)


def unidad(payload=None, capa=0):
    """Unidad de acceso HEVC: AUD + [SEI] + un NAL de vídeo (tipo 1) de la capa dada, con relleno para pasar de 64 B."""
    au = h.AUD + b"\x10"
    if payload:
        au += b"\x00\x00\x01" + sei_hdr10p(payload)
    h0, h1 = (1 << 1) | (capa >> 5), ((capa & 0x1F) << 3) | 1
    return au + b"\x00\x00\x01" + bytes([h0, h1]) + b"\xaa" * 80


def obu(tipo, cuerpo=b""):
    return bytes([tipo << 3 | 1 << 1]) + h.leb128(len(cuerpo)) + cuerpo


def leer_obus(b):
    i, out = 0, []
    while i < len(b):
        t = (b[i] >> 3) & 0xF
        tam, c = h.leer_leb128(b, i + 1)
        out.append((t, b[c:c + tam]))
        i = c + tam
    return out


class SacarDeHEVC(unittest.TestCase):
    def test_sei_con_prevencion_de_emulacion(self):
        nal = sei_hdr10p(HP)
        self.assertIn(b"\x00\x00\x03\x03", nal)            # el 00 00 03 del payload lleva EPB delante
        self.assertEqual(h.hdr10p_de_sei(nal), [HP])

    def test_otro_proveedor_no_cuenta(self):
        dolby = b"\xb5\x00\x3b\x00\x00\x08\x00\x37\xcd"
        self.assertEqual(h.hdr10p_de_sei(sei_hdr10p(dolby)), [])

    def test_unidades_y_orden_de_presentacion(self):
        flujo = io.BytesIO(unidad(HP + b"\x01") + unidad(HP + b"\x02") + unidad(None))
        dec = h.payloads_de_unidades(h.unidades(flujo, trozo=50))
        self.assertEqual(dec, [HP + b"\x01", HP + b"\x02", None])
        self.assertEqual(h.orden_presentacion(dec, [0, 2, 1]), [HP + b"\x01", None, HP + b"\x02"])
        with self.assertRaises(RuntimeError):
            h.orden_presentacion(dec, [0, 1])

    def test_sin_hdr10p_no_importa_que_no_cuadren_los_paquetes(self):
        """Los Mitchell: 40 paquetes vacíos y ningún HDR10+; no hay nada que ordenar, así que no es un fallo."""
        ff = mock.Mock(stdout=io.BytesIO(unidad(None) + unidad(None)))
        with mock.patch.object(h.subprocess, "Popen", return_value=ff), mock.patch.object(h.os.path, "isfile", return_value=True), \
                mock.patch.object(h, "pts_de_framecrc", return_value=[0, 1, 2]):
            self.assertEqual(h.extraer("a.mkv", "ffmpeg", "ffprobe"), [None, None])

    def test_capa_de_mejora_dolby_vision_p7(self):
        """La unidad de la capa de mejora trae el HDR10+ del fotograma base siguiente."""
        flujo = io.BytesIO(unidad(HP + b"\x09", capa=1) + unidad(None) + unidad(None))
        self.assertEqual(h.payloads_de_unidades(h.unidades(flujo)), [HP + b"\x09", None])


class MeterEnAV1(unittest.TestCase):
    def flujo(self, n, viejo_t35=False):
        b = b""
        for k in range(n):
            b += obu(2)                                    # delimitador temporal
            if k == 0:
                b += obu(1, b"\x00\x00")                   # cabecera de secuencia
            if viejo_t35:
                b += obu(5, h.leb128(4) + b"\xb5\x00\x3b" + b"\x80")   # RPU de Dolby: se queda
                b += h.obu_t35(HP + b"w")                           # HDR10+ viejo: fuera
            b += obu(6, bytes([k]) * 20)                   # fotograma
        return b

    def test_mete_uno_por_fotograma_y_quita_los_viejos(self):
        obus = [h.obu_t35(HP + bytes([k])) if k != 1 else None for k in range(3)]
        sal = io.BytesIO()
        tus, metidos, quitados = h.inyectar(io.BytesIO(self.flujo(3, viejo_t35=True)), sal, obus, trozo=7)
        self.assertEqual((tus, metidos, quitados), (3, 2, 3))
        tipos = [(t, c) for t, c in leer_obus(sal.getvalue())]
        self.assertEqual([t for t, _ in tipos], [2, 1, 5, 5, 6, 2, 5, 6, 2, 5, 5, 6])
        meta = [c for t, c in tipos if t == 5]
        dolby = h.leb128(4) + b"\xb5\x00\x3b" + b"\x80"      # el RPU de Dolby Vision (perfil 10) no se toca
        self.assertEqual(meta, [dolby, h.leb128(4) + HP + b"\x00" + b"\x80", dolby, dolby,
                                h.leb128(4) + HP + b"\x02" + b"\x80"])

    def test_flujo_cortado_falla(self):
        with self.assertRaises(ValueError):
            h.inyectar(io.BytesIO(self.flujo(2)[:-3]), io.BytesIO(), [])

    def test_leb128_ida_y_vuelta(self):
        for n in (0, 1, 127, 128, 300, 1 << 20):
            self.assertEqual(h.leer_leb128(h.leb128(n), 0), (n, len(h.leb128(n))))


class SacarDeAV1(unittest.TestCase):
    """Antes solo se sabía sacar de HEVC: un 4K AV1 con HDR10+ reconvertido a AV1 lo perdía (Bugonia, 2026-12-07)."""
    def test_un_payload_por_unidad_temporal(self):
        b = b""
        for k in range(3):
            b += obu(2)
            if k == 0:
                b += obu(1, b"\x00\x00")
                b += obu(5, h.leb128(2) + b"\x01\x02\x03\x80")           # MDCV/CLL: no es HDR10+
            if k != 1:
                b += h.obu_t35(HP + bytes([k]))
            b += obu(5, h.leb128(4) + b"\xb5\x00\x3b\x00\x80")           # Dolby: no cuenta
            b += obu(6, bytes([k]) * 20)
        self.assertEqual(h.payloads_de_obus(io.BytesIO(b), trozo=5), [HP + b"\x00", None, HP + b"\x02"])

    def test_ida_y_vuelta_con_inyectar(self):
        hp = [HP + b"\x07", HP + b"\x08"]
        b = obu(2) + obu(6, b"\x01" * 9) + obu(2) + obu(6, b"\x02" * 9)
        sal = io.BytesIO()
        h.inyectar(io.BytesIO(b), sal, [h.obu_t35(x) for x in hp])
        sal.seek(0)
        self.assertEqual(h.payloads_de_obus(sal), hp)


class Montaje(unittest.TestCase):
    def test_espera_al_video_al_intercalar(self):
        """Sin -max_interleave_delta 0 el vídeo quedaba gigas detrás del audio y Android TV no arrancaba (Bugonia)."""
        c = h.comando_montaje("ffmpeg", "24000/1001", "v.obu", "peli.mkv", "t.mkv")
        self.assertEqual(c[c.index("-max_interleave_delta") + 1], "0")
        self.assertLess(c.index("-max_interleave_delta"), c.index("t.mkv"))


class NombreSinDV(unittest.TestCase):
    def test_quita_dv_y_deja_hdr10plus(self):
        from forjarr.encoders import nombre_nuevo, sin_dv
        casos = {
            "Bugonia (2025) [MA WEB-DL 2160p HEVC DV-HDR10+ ES Subs][HDO].mkv": "Bugonia (2025) [MA WEB-DL 2160p AV1 HDR10+ ES Subs][HDO].mkv",
            "Peli.2026.2160p.WEB-DL.DV.HDR10+.x265-GRP.mkv": "Peli.2026.2160p.WEB-DL.HDR10+.AV1-GRP.mkv",
            "En.busca.(2026).WEB-DL.2160p.x265.Dolby.Vision.HDR-EAC3.mkv": "En.busca.(2026).WEB-DL.2160p.AV1.HDR-EAC3.mkv",
            "Dvorak (2020) x265.mkv": "Dvorak (2020) AV1.mkv",
        }
        for n, esperado in casos.items():
            self.assertEqual(sin_dv(nombre_nuevo(n, "av1")), esperado)


class RemuxYDosArr(unittest.TestCase):
    def test_recodificado_no_es_remux(self):
        from forjarr.encoders import nombre_nuevo
        self.assertEqual(nombre_nuevo("12 hombres (1957) 4K UHDRemux HEVC.mkv", "av1"), "12 hombres (1957) 4K BluRay AV1.mkv")
        self.assertEqual(nombre_nuevo("Valkiria (2008) BDRemux x264.mkv", "hevc"), "Valkiria (2008) BluRay h265.mkv")
        self.assertEqual(nombre_nuevo("Peli.2020.BluRay.Remux.x264.mkv", "hevc"), "Peli.2020.BluRay.h265.mkv")
        self.assertEqual(nombre_nuevo("Peli UHDRemux.mkv", "copiar"), "Peli UHDRemux.mkv")

    def test_segundo_radarr(self):
        from forjarr.plugins import arr
        apps = list(arr._apps({"radarr_url": "http://a", "radarr_key": "1", "radarr2_url": "http://b/", "radarr2_key": "2"}))
        self.assertEqual([(a[0], a[1]) for a in apps], [("radarr", "http://a"), ("radarr", "http://b")])


if __name__ == "__main__":
    unittest.main()
