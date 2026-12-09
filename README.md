# Wallpaper Controller for Omarchy

An Omarchy Quickshell plugin for picking and rotating wallpapers: Wallpaper
Engine video projects, local videos and images. Omarchy's own engine (OWE)
draws them: the controller hands each choice to `omarchy-theme-bg-set`, so
videos, stills, multi-monitor spans (`[span] groups` in OWE's
`~/.config/owe/config.toml`) and the lock screen all follow Omarchy's
background. It also syncs the theme to the wallpaper with Aether.

**Repository description:** Omarchy wallpaper manager for Wallpaper Engine videos, local videos and images, drawn by Omarchy's engine, with rotation and Aether theme sync.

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
- **Workshop items:** only `video` projects whose file is a video are listed.
  Scene and web projects need Wallpaper Engine's renderer, so they are hidden
  from the picker and skipped by rotation; their ids stay in the config.
- **Add** takes images and videos (`mp4`, `webm`, `m4v`, `mkv`, `mov`). A
  video gets a poster frame for the picker and the theme.
- **Stop** sets an opaque black background and persists across rotation and
  session restore; selecting or cycling a wallpaper re-enables it.
- **Restore** (plugin startup) does nothing when Omarchy's background already
  is the saved wallpaper, so playback never restarts needlessly.
- **Lock screen:** the controller no longer rotates a separate lock video.
  The first apply after upgrading clears a lock video an older version set.
- Helper commands are serialized with an advisory lock. An upgrade stops a
  `linux-wallpaperengine` an older version started.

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
- Wallpaper Engine projects must be installed locally (Steam Workshop folder).
