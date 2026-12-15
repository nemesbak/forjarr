"""El freno (alguien transcodificando) solo para la GPU del nodo: la CPU sigue convirtiendo."""
import types
import unittest

from forjarr.node import Nodo


class CederSoloGpu(unittest.TestCase):
    def nodo(self, freno, ceder=True):
        n = types.SimpleNamespace(cfg={"ceder": ceder, "pausar_si": []}, freno=freno)
        return lambda motor=None: Nodo.motivo_pausa(n, motor)

    def test_freno_solo_gpu(self):
        m = self.nodo("emby: a viendo algo transcodificado")
        self.assertTrue(m("nvenc"))
        self.assertIsNone(m("cpu"))

    def test_sin_ceder(self):
        self.assertIsNone(self.nodo("x", ceder=False)("nvenc"))


if __name__ == "__main__":
    unittest.main()
