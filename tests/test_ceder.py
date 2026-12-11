"""El plugin del servidor multimedia congela los nodos que ceden: con una transcodificación o con muchas personas viendo."""
import unittest
import unittest.mock as mock

from forjarr.plugins import servidor_multimedia as sm

OPTS = {"emby_url": "http://emby", "emby_key": "k"}
DIRECTO = {"NowPlayingItem": {"Name": "x"}, "UserName": "a"}
TRANS = {"NowPlayingItem": {"Name": "y"}, "UserName": "b", "TranscodingInfo": {"IsVideoDirect": False}}


class Ceder(unittest.TestCase):
    def ocupado(self, sesiones, **kw):
        with mock.patch.object(sm, "pedir", return_value=sesiones):
            return sm.ocupado(dict(OPTS, **kw))

    def test_transcodificacion(self):
        self.assertIn("transcodificado", self.ocupado([DIRECTO, TRANS]))

    def test_personas_viendo(self):
        self.assertIsNone(self.ocupado([DIRECTO, DIRECTO]))                    # sin tope: solo cuenta transcodificar
        self.assertIsNone(self.ocupado([DIRECTO, {}], ceder_viendo=2))          # una sesión abierta sin ver nada no cuenta
        self.assertIn("2 personas", self.ocupado([DIRECTO, DIRECTO], ceder_viendo=2))


if __name__ == "__main__":
    unittest.main()
