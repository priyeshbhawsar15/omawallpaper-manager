import unittest
from pathlib import Path


class BlackSurfaceTests(unittest.TestCase):
    def test_background_surface_is_opaque_and_not_gated_on_static_wallpaper(self):
        qml = (Path(__file__).resolve().parents[1] / "Service.qml").read_text()
        panel = qml.split("PanelWindow {", 1)[1].split("Image {", 1)[0]
        self.assertIn('visible: true', panel)
        self.assertIn('color: "#000000"', panel)
        self.assertIn('WlrLayershell.layer: WlrLayer.Background', panel)
        self.assertIn('visible: root.active.kind === "static"', qml.split("Image {", 1)[1])
