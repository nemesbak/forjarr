"""Plugin *arr: con «renombrar», tras el reescaneo se pide RenameFiles y la ruta nueva vuelve en ctx["renombrado"]."""
import unittest
import unittest.mock as mock

from forjarr.plugins import arr

D = ("sonarr", "http://s", {}, "episodefile", 7)


class Renombrar(unittest.TestCase):
    def test_renombra_y_devuelve_la_ruta(self):
        llamadas = []

        def pedir(url, metodo="GET", datos=None, cabeceras=None, timeout=None):
            llamadas.append((url, metodo, datos))
            if url.endswith("/episodefile?seriesId=7"):
                return [{"id": 3, "path": "/m/S/ep [h264].mkv"}]
            if url.endswith("/episodefile/3"):
                return {"id": 3, "path": "/m/S/ep [x265].mkv"}
            return {}
        ctx = {"nuevo": "/m/S/ep [h264].mkv", "datos": {"arr": {"d": D}}}
        with mock.patch.object(arr, "pedir", pedir), mock.patch.object(arr.time, "sleep"):
            arr.despues_de_cambiar(ctx, {"renombrar": True, "heredar": True})
        self.assertEqual(ctx["renombrado"], "/m/S/ep [x265].mkv")
        self.assertIn({"name": "RenameFiles", "seriesId": 7, "files": [3]}, [c[2] for c in llamadas])

    def test_sin_opcion_no_renombra(self):
        ctx = {"nuevo": "/m/x.mkv", "datos": {"arr": {"d": D}}}
        with mock.patch.object(arr, "pedir", return_value=[]) as p:
            arr.despues_de_cambiar(ctx, {})
        self.assertEqual(p.call_count, 1)                    # solo el RescanSeries
        self.assertNotIn("renombrado", ctx)


if __name__ == "__main__":
    unittest.main()
