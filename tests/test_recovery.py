import tempfile
import unittest
from pathlib import Path
from unittest import mock
from test_wallpaper_controller import controller as c


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = 100
        self.outputs = [{"name": n, "dpmsStatus": True, "width": 1920} for n in ("DP-6", "DP-5", "DP-4")]
        self.config = {"wallpaperEnabled": True, "active": "we:test", "lastChanged": 10, "spanGroups": [["DP-5", "DP-4"]]}
        patches = [mock.patch.object(c, "STATE", Path(self.tmp.name)),
                   mock.patch.object(c, "load_config", return_value=self.config),
                   mock.patch.object(c, "monitors", side_effect=lambda: self.outputs),
                   mock.patch.object(c.time, "time", side_effect=lambda: self.now),
                   mock.patch.object(c, "entry_by_id", return_value={"id": "we:test", "valid": True, "kind": "live", "title": "test"}),
                   mock.patch.object(c, "is_live_running", return_value=True),
                   mock.patch.object(c, "stop_renderer"), mock.patch.object(c, "write_active")]
        for patch in patches:
            patch.start(); self.addCleanup(patch.stop)
        self.launch = mock.patch.object(c, "launch_live").start()
        self.addCleanup(mock.patch.stopall)

    def tick(self, seconds=0, request=False):
        self.now += seconds
        return c.recover(request=request)

    def settle(self):
        self.tick(); self.tick(4)

    def test_same_topology_dpms_wake_rebuilds_alive_surfaces_once(self):
        self.settle(); self.launch.reset_mock()
        for output in self.outputs: output["dpmsStatus"] = False
        self.tick(); self.tick(20); self.launch.assert_not_called()
        for output in self.outputs: output["dpmsStatus"] = True
        self.tick(); self.tick(2); self.launch.assert_not_called()
        self.tick(2); self.tick(30)
        self.launch.assert_called_once()
        self.assertEqual(self.config["lastChanged"], 10)
        self.assertEqual(self.config["spanGroups"], [["DP-5", "DP-4"]])

    def test_unlock_same_topology_and_rapid_requests_coalesce(self):
        self.settle(); self.launch.reset_mock()
        self.tick(10, request=True); self.tick(1, request=True)
        self.tick(3); self.tick(request=True); self.tick(4)
        self.launch.assert_called_once()

    def test_topology_must_settle(self):
        self.settle(); self.launch.reset_mock()
        self.outputs = self.outputs[:1]; self.tick(); self.tick(2)
        self.outputs.append({"name": "DP-5", "dpmsStatus": True}); self.tick()
        self.tick(2); self.launch.assert_not_called()
        self.tick(2); self.launch.assert_called_once()

    def test_saved_stop_never_restarts(self):
        self.config["wallpaperEnabled"] = False
        self.settle(); self.tick(10, request=True); self.tick(4)
        self.launch.assert_not_called()

    def test_failed_launch_not_retried_every_poll(self):
        self.launch.side_effect = RuntimeError("unavailable")
        self.tick()
        with self.assertRaises(RuntimeError): self.tick(4)
        self.tick(60); self.tick(60)
        self.launch.assert_called_once()

    def test_stop_and_disabled_restore_keep_black(self):
        with mock.patch.object(c, "save_config"), mock.patch.object(c, "ensure_transparent") as black, mock.patch("builtins.print"):
            c.main(["wallpaper-controller", "stop"])
            self.assertFalse(self.config["wallpaperEnabled"])
            black.assert_called_once()
            black.reset_mock()
            self.assertTrue(c.restore()["disabled"])
            black.assert_called_once()
        self.launch.assert_not_called()

    def test_black_asset_is_opaque_even_on_restore(self):
        with mock.patch.object(c, "TRANSPARENT", Path(self.tmp.name) / "black.png"), mock.patch.object(c, "run") as run:
            c.ensure_transparent()
        self.assertIn("xc:#000000", run.call_args_list[0].args[0])
        self.assertNotIn("xc:none", run.call_args_list[0].args[0])


if __name__ == "__main__": unittest.main()
