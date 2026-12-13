"""La versión del código y la última del CHANGELOG van a la par (la 1.1.0 se publicó con el código diciendo 1.0.0)."""
import os
import re
import unittest

from forjarr.common import VERSION

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Version(unittest.TestCase):
    def test_changelog_al_dia(self):
        with open(os.path.join(RAIZ, "CHANGELOG.md"), encoding="utf-8") as f:
            ultima = re.search(r"^## (\d+\.\d+\.\d+)", f.read(), re.M).group(1)
        self.assertEqual(VERSION, ultima)


if __name__ == "__main__":
    unittest.main()
