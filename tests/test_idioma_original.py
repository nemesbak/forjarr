import unittest
import unittest.mock as mock

from forjarr import encoders as e
from forjarr import server
from forjarr.plugins import arr


def probe(*langs):
    return {"streams": [{"codec_type": "video"}] + [{"codec_type": "audio", "index": i + 1, "tags": {"language": l}}
                                                     for i, l in enumerate(langs)]}


class Original(unittest.TestCase):
    def test_sin_resolver_se_quedan_todos(self):
        a, _ = e.pistas(probe("spa", "kor", "eng", "fre"), {"idiomas_audio": "es, original"})
        self.assertEqual(len(a), 4)

    def test_resuelto_quita_los_demas(self):
        with mock.patch.object(server, "activos", return_value=[(arr, {})]), \
                mock.patch.object(arr, "idioma_original", return_value="ko"):
            prf = server.resolver_original({"idiomas_audio": "es, original"}, "/x/peli.mkv")
        self.assertEqual(prf["idiomas_audio"], "es, ko")
        a, _ = e.pistas(probe("spa", "kor", "eng", "fre"), prf)
        self.assertEqual([s["tags"]["language"] for s in a], ["spa", "kor"])

    def test_vacio_no_toca_nada(self):
        a, _ = e.pistas(probe("spa", "kor", "eng"), {"idiomas_audio": ""})
        self.assertEqual(len(a), 3)

    def test_iso_desde_radarr(self):
        arr._cache["http://r"] = (9e18, [{"id": 7, "path": "/pelis/A", "originalLanguage": {"name": "Korean"}}])
        with mock.patch.object(arr, "_dueno", return_value=("radarr", "http://r", {}, "moviefile", 7, 0)):
            self.assertEqual(arr.idioma_original("/pelis/A/a.mkv", {}), "ko")
        arr._cache.clear()


if __name__ == "__main__":
    unittest.main()
