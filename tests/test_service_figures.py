import unittest
import xml.etree.ElementTree as ET
from scripts.service_figures import assets, load, OUT


class Figures(unittest.TestCase):
    def test_checked_in_figures_and_tables(self):
        data = assets(load())
        self.assertEqual(len(data), 8)
        for name, content in data.items():
            self.assertEqual((OUT/'assets'/name).read_text(encoding='utf-8'), content)
            if name.endswith('.svg'):
                root = ET.fromstring(content)
                self.assertTrue(root.findall('.//{*}circle'))
            else:
                self.assertIn(r'\end{tabular}', content)
