"""Con versión nueva pendiente y una conversión larga de CPU en marcha, la GPU sigue pidiendo trabajo (solo GPU)."""
import contextlib
import threading
import types
import unittest
import unittest.mock as mock

from forjarr import node


class Basta(BaseException):
    pass


def nodo(trabajos):
    n = node.Nodo.__new__(node.Nodo)
    n._lock = threading.Lock()
    n.trabajos = trabajos
    n.drenando, n.pausa, n.cfg_recibida, n.freno = True, False, True, None
    n.caps = {}
    n.cfg = {"huecos_gpu": 2, "huecos_cpu": 2, "horario": "", "pausar_si": [], "ceder": True}
    n.actualizar = mock.MagicMock()
    n.api = mock.MagicMock(return_value={})
    return n


def una_vuelta(n):
    with mock.patch.object(node.time, "sleep", side_effect=Basta), mock.patch.object(node, "despierto"):
        with contextlib.suppress(Basta):
            n.bucle_trabajo()


class DrenarGpu(unittest.TestCase):
    def test_cpu_larga_la_gpu_sigue(self):
        n = nodo({1: types.SimpleNamespace(motor="cpu")})
        una_vuelta(n)
        n.api.assert_called_once_with("/api/nodo/pedir", {"libres": {"gpu": 2, "cpu": 0}})
        n.actualizar.assert_not_called()

    def test_solo_gpu_en_marcha_espera(self):
        n = nodo({1: types.SimpleNamespace(motor="amf")})
        una_vuelta(n)
        n.api.assert_not_called()

    def test_sin_trabajos_se_actualiza(self):
        n = nodo({})
        una_vuelta(n)
        n.actualizar.assert_called_once()
        n.api.assert_not_called()


if __name__ == "__main__":
    unittest.main()
