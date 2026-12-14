"""The controller hands wallpapers from watched folders and added files to
Omarchy's engine (OWE) through omarchy-theme-bg-set."""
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
        self.folder = self.root / "wallpapers"
        (self.folder / "nested").mkdir(parents=True)
        self.clip = self.folder / "Clip.mp4"
        self.clip.write_bytes(b"v")
        (self.folder / "nested/Other.webm").write_bytes(b"v")
        (self.folder / "Broken.mp4").write_bytes(b"<Error>AccessDenied</Error>")
        (self.folder / ".hidden.mp4").write_bytes(b"v")
        (self.folder / "notes.txt").write_bytes(b"t")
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
            "POSTERS": state / "posters",
            "MEDIA_CACHE": state / "media.json",
            "MEDIA_LOCK": state / "media.lock",
            "LOCK_STATE": state / "lock-video.json",
            "TRANSPARENT": self.root / "black.png",
            "CURRENT_BACKGROUND": self.link,
        }.items():
            patch = mock.patch.object(c, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(c, "run", side_effect=self.fake_run)
        patch.start()
        self.addCleanup(patch.stop)

    def fake_run(self, args, check=False, env=None):
        self.calls.append([str(a) for a in args])
        self.envs[str(args[0])] = env
        if args[0] == "ffprobe":
            playable = Path(args[-1]).read_bytes() != b"<Error>AccessDenied</Error>"
            return subprocess.CompletedProcess(args, 0 if playable else 1, "video\n" if playable else "", "")
        # magick and ffmpeg write their output as the last argument.
        if args[0] in ("magick", "ffmpeg"):
            Path(args[-1]).parent.mkdir(parents=True, exist_ok=True)
            Path(args[-1]).write_bytes(b"x")
        return subprocess.CompletedProcess(args, 0, "ok\n", "")

    def save(self, **values):
        config = c.defaults()
        config["folders"] = [str(self.folder)]
        config.update(values)
        c.save_config(config)

    def bg_sets(self):
        return [call[1] for call in self.calls if call[0] == "omarchy-theme-bg-set"]

    def ids(self):
        return {Path(e["path"]).name: e["id"] for e in c.entries()}

    def test_folder_lists_playable_files_only(self):
        self.save()
        self.assertEqual(sorted(self.ids()), ["Clip.mp4", "Other.webm"])

    def test_folder_files_rotate_without_selecting(self):
        self.save()
        ids = self.ids()
        self.assertEqual(sorted(c.rotation(c.load_config())), sorted(ids.values()))
        result = c.cycle()
        self.assertIn(result["active"], ids.values())

    def test_new_file_joins_rotation(self):
        self.save()
        before = set(c.rotation(c.load_config()))
        (self.folder / "New.mkv").write_bytes(b"v")
        after = set(c.rotation(c.load_config()))
        self.assertEqual(after - before, {c.folder_id((self.folder / "New.mkv").resolve())})

    def test_toggle_excludes_folder_file(self):
        self.save()
        clip = self.ids()["Clip.mp4"]
        c.toggle_cycle(clip)
        self.assertNotIn(clip, c.rotation(c.load_config()))
        self.assertEqual(c.load_config()["excluded"], [clip])
        c.toggle_cycle(clip)
        self.assertIn(clip, c.rotation(c.load_config()))

    def test_probe_is_cached(self):
        self.save()
        c.entries(); c.entries()
        probes = [call for call in self.calls if call[0] == "ffprobe"]
        self.assertEqual(len(probes), 3, "one probe per file, then the cache")

    def test_scan_makes_posters_and_prunes(self):
        self.save()
        result = c.scan(c.load_config())
        self.assertEqual(result["unplayable"], [str((self.folder / "Broken.mp4").resolve())])
        entry = next(e for e in c.entries() if e["title"] == "Clip")
        self.assertTrue(Path(entry["preview"]).is_file())
        self.clip.unlink()
        c.scan(c.load_config())
        self.assertFalse(Path(entry["preview"]).exists(), "poster of a deleted file is removed")
        self.assertNotIn(str(self.clip.resolve()), c.load_cache())

    def test_apply_video_sets_background(self):
        self.save()
        c.apply(self.ids()["Clip.mp4"])
        self.assertEqual(self.bg_sets(), [str(self.clip.resolve())])

    def test_apply_static_sets_original_image(self):
        self.save(static=[{"id": "static:a", "path": str(self.image), "title": "still"}])
        c.apply("static:a")
        self.assertEqual(self.bg_sets(), [str(self.image)])
        self.assertFalse(any("-crop" in call for call in self.calls), "no per-monitor frames")

    def test_static_needs_selection(self):
        self.save(static=[{"id": "static:a", "path": str(self.image), "title": "still"}])
        self.assertNotIn("static:a", c.rotation(c.load_config()))
        c.toggle_cycle("static:a")
        self.assertIn("static:a", c.rotation(c.load_config()))

    def test_workshop_ids_are_dropped(self):
        self.save(cycle=["we:1", "static:a"], shuffleRemaining=["we:2"], active="we:1",
                  renderer={"fps": 30}, spanGroups=[["DP-5"]], migratedLegacy=True)
        config = c.load_config()
        self.assertEqual((config["cycle"], config["shuffleRemaining"], config["active"]), (["static:a"], [], ""))
        for key in ("renderer", "spanGroups", "migratedLegacy"):
            self.assertNotIn(key, config)

    def test_restore_from_workshop_picks_folder_video(self):
        self.save(active="we:1")
        result = c.restore()
        self.assertIn(result["active"], self.ids().values())
        self.assertEqual(len(self.bg_sets()), 1)

    def test_add_and_remove_folder(self):
        config = c.defaults(); c.save_config(config)
        c.add_folder(str(self.folder)); c.add_folder(str(self.folder))
        self.assertEqual(c.load_config()["folders"], [str(self.folder.resolve())])
        c.remove_folder(str(self.folder))
        self.assertEqual(c.load_config()["folders"], [])
        with self.assertRaises(RuntimeError):
            c.add_folder(str(self.root / "missing"))

    def test_background_before_theme(self):
        # The wallpaper shows at once; the theme catches up after it.
        self.save()
        c.scan(c.load_config())
        c.apply(self.ids()["Clip.mp4"])
        names = [call[0] for call in self.calls]
        self.assertIn("aether", names)
        self.assertLess(names.index("omarchy-theme-bg-set"), names.index("aether"))

    def test_theme_leaves_background_alone(self):
        # aether would otherwise switch the background to its preview image.
        self.save()
        c.scan(c.load_config())
        c.apply(self.ids()["Clip.mp4"])
        env = self.envs["aether"] or {}
        shim = Path(env.get("PATH", "").split(":")[0]) / "omarchy-shell"
        self.assertEqual(shim, c.AETHER_SHIMS / "omarchy-shell")
        self.assertTrue(env.get("WALLPAPER_CONTROLLER_OMARCHY_SHELL"))
        self.assertEqual(self.bg_sets(), [str(self.clip.resolve())])

    def test_aether_shim_drops_only_background_switches(self):
        shim = str(c.AETHER_SHIMS / "omarchy-shell")
        env = {"PATH": "/usr/bin:/bin", "WALLPAPER_CONTROLLER_OMARCHY_SHELL": "/bin/echo"}
        dropped = subprocess.run([shim, "shell", "switchBackground", "/x.png"], env=env, capture_output=True, text=True)
        self.assertEqual((dropped.returncode, dropped.stdout), (0, "ok\n"))
        passed = subprocess.run([shim, "shell", "applyTheme", "abc"], env=env, capture_output=True, text=True)
        self.assertEqual(passed.stdout, "shell applyTheme abc\n")

    def test_restore_noop_when_current(self):
        self.save()
        clip = self.ids()["Clip.mp4"]
        self.save(active=clip)
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.clip)
        self.calls.clear()
        c.restore()
        self.assertEqual(self.bg_sets(), [])

    def test_restore_applies_when_link_differs(self):
        self.save()
        self.save(active=self.ids()["Clip.mp4"])
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.image)
        c.restore()
        self.assertEqual(self.bg_sets(), [str(self.clip.resolve())])

    def test_stop_sets_black(self):
        self.save()
        with mock.patch("builtins.print"):
            c.main(["wallpaper-controller", "stop"])
        self.assertEqual(self.bg_sets(), [str(c.TRANSPARENT)])
        self.assertFalse(c.load_config()["wallpaperEnabled"])

    def test_apply_clears_lock_video(self):
        self.save()
        c.save_lock_state({"activeVideo": str(self.clip)})
        clip = self.ids()["Clip.mp4"]
        c.apply(clip)
        c.apply(clip)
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
        self.assertEqual(self.bg_sets(), [str(video.resolve())])

    def test_removed_commands(self):
        for command in ("lock-cycle", "migrate-legacy"):
            with mock.patch("builtins.print") as printed, self.assertRaises(SystemExit):
                c.main(["wallpaper-controller", command])
            self.assertIn("usage", printed.call_args[0][0])

    def test_no_workshop_or_renderer_left(self):
        source = c.__loader__.get_source(c.__name__) if hasattr(c.__loader__, "get_source") else ""
        for gone in ("431960", "linux-wallpaperengine", "project.json"):
            self.assertNotIn(gone, source)


class ServiceQml(unittest.TestCase):
    def test_no_own_background_surface_or_lock_rotation(self):
        qml = (Path(__file__).resolve().parents[1] / "Service.qml").read_text()
        for gone in ("PanelWindow", "wallpaper-controller-static", "lock-due", "lock-restore", '"recover"'):
            self.assertNotIn(gone, qml)
        self.assertIn('"restore"', qml)
        self.assertIn('"due"', qml)
        self.assertIn('"scan"', qml)


if __name__ == "__main__":
    unittest.main()
