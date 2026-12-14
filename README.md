# Wallpaper Controller for Omarchy

An Omarchy Quickshell plugin for picking and rotating wallpapers: every video
and image in the folders it watches, plus files added one by one. Omarchy's own engine (OWE)
draws them: the controller hands each choice to `omarchy-theme-bg-set`, so
videos, stills, multi-monitor spans (`[span] groups` in OWE's
`~/.config/owe/config.toml`) and the lock screen all follow Omarchy's
background. It also syncs the theme to the wallpaper with Aether.

**Repository description:** Omarchy wallpaper manager for watched video and image folders, drawn by Omarchy's engine, with automatic rotation and Aether theme sync.

## Install

Install the runtime requirements first:

```bash
omarchy pkg aur add aether
omarchy pkg add imagemagick zenity ffmpeg
```

`owe` ships with Omarchy. Then install and enable the plugin:

```bash
omarchy plugin add https://github.com/priyeshbhawsar15/omawallpaper-manager.git --enable
```

Open **Wallpaper Controller** from the Omarchy menu under Style.

- **Apply** sets the wallpaper as Omarchy's background first, so it shows at
  once, then runs Aether on the wallpaper's preview. Aether runs with
  `bin/aether-shims/omarchy-shell` first on its PATH, which drops Aether's
  switch to its own preview image and passes every other shell call through.
- **Watched folders:** **Add folder** (or `wallpaper-controller add-folder DIR`)
  watches a folder and its subfolders. Every video (`mp4`, `webm`, `m4v`,
  `mkv`, `mov`) and image in it is in the shuffle rotation unless you switch
  its marker off, and a file you drop in later joins the rotation on the next
  minute's scan, with no other step. Hidden files are skipped, and so is a file
  `ffprobe` finds no picture in, such as a broken or half-copied download.
  `wallpaper-controller remove-folder DIR` stops watching one.
- **Scan:** `wallpaper-controller scan` probes new files and makes their
  poster frames; the plugin runs it at startup, every minute and when the
  picker opens. Results are cached by path, size and modification time in
  `~/.local/state/omarchy/wallpaper-controller/media.json`, so only new or
  changed files cost anything. Posters of deleted files are removed.
- **Add files** takes single images and videos from anywhere. They join the
  rotation only when you switch their marker on. A video gets a poster frame
  for the picker and the theme.
- **Stop** sets an opaque black background and persists across rotation and
  session restore; selecting or cycling a wallpaper re-enables it.
- **Restore** (plugin startup) does nothing when Omarchy's background already
  is the saved wallpaper, so playback never restarts needlessly.
- **Lock screen:** the controller no longer rotates a separate lock video.
  The first apply after upgrading clears a lock video an older version set.
- Helper commands are serialized with an advisory lock; `scan` runs beside
  them, so a long first scan does not hold up applying or rotating.
- **Wallpaper Engine:** 1.2.0 dropped Steam Wallpaper Engine projects. Their
  `we:` ids and the old renderer settings are removed from the config on the
  next save; a saved Workshop choice is replaced by a pick from the rotation.

On a Quattro setup,
`Super+Alt+W` can be bound to:

```bash
omarchy-shell shell summon priyesh.wallpaper-controller
```

## Update and remove

```bash
omarchy plugin update priyesh.wallpaper-controller
omarchy plugin remove priyesh.wallpaper-controller
```

The plugin keeps its selection and rotation state in
`~/.config/omarchy/wallpaper-controller.json`; removing the plugin does not
delete that state or your wallpaper files. To set a black background and remove the
installed helper before removal, run:

```bash
~/.config/omarchy/plugins/priyesh.wallpaper-controller/uninstall.sh
```

## Notes

- The plugin boots a small helper into `~/.local/bin` when Quickshell loads it.
