"""Regression: Home Assistant custom panel must use the defined JS tag."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "mytesy"

class TestSchedulePanelRegistration(unittest.TestCase):
    def test_panel_tag_and_asset_version_match(self):
        py = (ROOT / "schedule_frontend.py").read_text()
        js = (ROOT / "www/schedule-editor.js").read_text()
        panel = re.search(r'PANEL_NAME\s*=\s*"([^"]+)"', py).group(1)
        self.assertIn(f"customElements.define('{panel}'", js)
        version = json.loads((ROOT / "manifest.json").read_text())["version"]
        self.assertEqual(panel, "mytesy-schedule-panel-" + version.replace(".", "-"))
        for asset in ("schedule-editor", "schedule-entity"):
            self.assertIn(f"{asset}-{version}.js", py)

if __name__ == "__main__": unittest.main()
