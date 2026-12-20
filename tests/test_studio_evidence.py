import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StudioEvidenceTests(unittest.TestCase):
    def test_node_evidence_component(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node not installed')
        run = subprocess.run(
            [node, str(ROOT / 'tests/browser/evidence.test.cjs')],
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn('evidence component', run.stdout)

    def test_shared_component_wiring(self):
        dash = (ROOT / 'src/rbco_studio/web/dashboard.js').read_text(encoding='utf-8')
        studio = (ROOT / 'src/rbco_studio/web/studio.js').read_text(encoding='utf-8')
        browser = (ROOT / 'scripts/check_browser.cjs').read_text(encoding='utf-8')
        index = (ROOT / 'src/rbco_studio/web/index.html').read_text(encoding='utf-8')
        self.assertIn("from './evidence.js'", dash)
        self.assertIn('export {EVIDENCE, badge, num, tile, pct, sci, esc}', dash)
        self.assertIn('import {mountDashboard,badge,num}', studio)
        self.assertIn('badgedIn', browser)
        self.assertIn('[data-evidence]', browser)
        self.assertIn('data-num="1"', index)


if __name__ == '__main__':
    unittest.main()