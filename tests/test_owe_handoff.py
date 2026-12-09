"""The controller hands wallpapers to Omarchy's engine (OWE) through
omarchy-theme-bg-set and no longer runs a renderer of its own."""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_wallpaper_controller import controller as c


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ws = self.root / "workshop"
        self.project("111", {"type": "Video", "file": "clip.mp4", "title": "Clip", "preview": "preview.jpg"})
        (self.ws / "111/clip.mp4").write_bytes(b"v")
        (self.ws / "111/preview.jpg").write_bytes(b"p")
        self.project("222", {"type": "scene", "title": "Scene"})
        self.project("333", {"type": "web", "title": "Web"})
        self.project("444", {"type": "video", "file": "anim.gif", "title": "Gif"})
        (self.ws / "444/anim.gif").write_bytes(b"g")
        self.image = self.root / "still.png"
        self.image.write_bytes(b"i")
        state = self.root / "state"
        self.link = self.root / "current/background"
        self.calls: list[list[str]] = []
        self.envs: dict[str, dict | None] = {}
        for name, value in {
            "CONFIG": self.root / "config.json",
            "STATE": state,
            "ACTIVE": state / "active.json",
            "LOCK_STATE": state / "lock-video.json",
            "TRANSPARENT": self.root / "black.png",
            "CURRENT_BACKGROUND": self.link,
            "WORKSHOP_CANDIDATES": [self.ws],
        }.items():
            patch = mock.patch.object(c, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(c, "run", side_effect=self.fake_run)
        patch.start()
        self.addCleanup(patch.stop)

    def project(self, ident, data):
        (self.ws / ident).mkdir(parents=True)
        (self.ws / ident / "project.json").write_text(json.dumps(data))

    def fake_run(self, args, check=False, env=None):
        self.calls.append([str(a) for a in args])
        self.envs[str(args[0])] = env
        # magick and ffmpeg write their output as the last argument.
        if args[0] in ("magick", "ffmpeg"):
            Path(args[-1]).parent.mkdir(parents=True, exist_ok=True)
            Path(args[-1]).write_bytes(b"x")
        return subprocess.CompletedProcess(args, 0, "ok\n", "")

    def save(self, **values):
        config = c.defaults()
        config.update(values)
        c.save_config(config)

    def bg_sets(self):
        return [call[1] for call in self.calls if call[0] == "omarchy-theme-bg-set"]

    def test_media_path(self):
        by_id = {e["workshopId"]: e for e in c.dynamic_entries()}
        self.assertEqual(c.media_path(by_id["111"]), str(self.ws / "111/clip.mp4"))
        self.assertIsNone(c.media_path(by_id["222"]))
        self.assertIsNone(c.media_path(by_id["444"]), "a .gif is not a video extension")

    def test_apply_video_sets_background(self):
        self.save()
        c.apply("we:111")
        self.assertEqual(self.bg_sets(), [str(self.ws / "111/clip.mp4")])
        self.assertFalse(any(call[0] == "linux-wallpaperengine" for call in self.calls))

    def test_apply_static_sets_original_image(self):
        self.save(static=[{"id": "static:a", "path": str(self.image), "title": "still"}])
        c.apply("static:a")
        self.assertEqual(self.bg_sets(), [str(self.image)])
        self.assertFalse(any("-crop" in call for call in self.calls), "no per-monitor frames")

    def test_scene_hidden_and_skipped(self):
        self.save(cycle=["we:222", "we:333", "we:111"])
        self.assertEqual([e["id"] for e in c.entries()], ["we:111"])
        result = c.cycle()
        self.assertEqual(result["active"], "we:111")
        self.assertEqual(c.load_config()["cycle"], ["we:222", "we:333", "we:111"], "scene entries stay in the config")

    def test_background_before_theme(self):
        # The wallpaper shows at once; the theme catches up after it.
        self.save()
        c.apply("we:111")
        names = [call[0] for call in self.calls]
        self.assertIn("aether", names)
        self.assertLess(names.index("omarchy-theme-bg-set"), names.index("aether"))

    def test_theme_leaves_background_alone(self):
        # aether would otherwise switch the background to its preview image.
        self.save()
        c.apply("we:111")
        env = self.envs["aether"] or {}
        shim = Path(env.get("PATH", "").split(":")[0]) / "omarchy-shell"
        self.assertEqual(shim, c.AETHER_SHIMS / "omarchy-shell")
        self.assertTrue(env.get("WALLPAPER_CONTROLLER_OMARCHY_SHELL"))
        self.assertEqual(self.bg_sets(), [str(self.ws / "111/clip.mp4")])

    def test_aether_shim_drops_only_background_switches(self):
        shim = str(c.AETHER_SHIMS / "omarchy-shell")
        env = {"PATH": "/usr/bin:/bin", "WALLPAPER_CONTROLLER_OMARCHY_SHELL": "/bin/echo"}
        dropped = subprocess.run([shim, "shell", "switchBackground", "/x.png"], env=env, capture_output=True, text=True)
        self.assertEqual((dropped.returncode, dropped.stdout), (0, "ok\n"))
        passed = subprocess.run([shim, "shell", "applyTheme", "abc"], env=env, capture_output=True, text=True)
        self.assertEqual(passed.stdout, "shell applyTheme abc\n")

    def test_restore_noop_when_current(self):
        self.save(active="we:111")
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.ws / "111/clip.mp4")
        c.restore()
        self.assertEqual(self.calls, [])

    def test_restore_applies_when_link_differs(self):
        self.save(active="we:111")
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.image)
        c.restore()
        self.assertEqual(self.bg_sets(), [str(self.ws / "111/clip.mp4")])

    def test_stop_sets_black(self):
        self.save(active="we:111")
        with mock.patch("builtins.print"):
            c.main(["wallpaper-controller", "stop"])
        self.assertEqual(self.bg_sets(), [str(c.TRANSPARENT)])
        self.assertFalse(c.load_config()["wallpaperEnabled"])

    def test_apply_clears_lock_video(self):
        self.save()
        c.save_lock_state({"activeVideo": str(self.ws / "111/clip.mp4")})
        c.apply("we:111")
        c.apply("we:111")
        clears = [call for call in self.calls if call[:3] == ["omarchy-shell", "lock", "clearVideo"]]
        self.assertEqual(len(clears), 1)

    def test_add_static_accepts_video(self):
        video = self.root / "local.mp4"
        video.write_bytes(b"v")
        self.save()
        added = c.add_static([str(video)])["added"]
        entry = c.entry_by_id(added[0])
        self.assertTrue(entry["valid"])
        self.assertTrue(Path(entry["preview"]).is_file(), "a poster for the picker")
        c.apply(added[0])
        self.assertEqual(self.bg_sets(), [str(video)])

    def test_lock_commands_removed(self):
        with mock.patch("builtins.print") as printed, self.assertRaises(SystemExit):
            c.main(["wallpaper-controller", "lock-cycle"])
        self.assertIn("usage", printed.call_args[0][0])


class ServiceQml(unittest.TestCase):
    def test_no_own_background_surface_or_lock_rotation(self):
        qml = (Path(__file__).resolve().parents[1] / "Service.qml").read_text()
        for gone in ("PanelWindow", "wallpaper-controller-static", "lock-due", "lock-restore", '"recover"'):
            self.assertNotIn(gone, qml)
        self.assertIn('"restore"', qml)
        self.assertIn('"due"', qml)


if __name__ == "__main__":
    unittest.main()
