# Wallpaper Controller for Omarchy

An Omarchy Quickshell plugin for rotating Wallpaper Engine projects and static
images. It can apply a wallpaper per monitor, rotate selected entries, and sync
the active wallpaper to the system theme with Aether. It regenerates the Aether
theme when restoring the active wallpaper after startup as well.

**Repository description:** Omarchy wallpaper manager for Wallpaper Engine and static-image rotation with Aether theme sync.

## Install

Install the runtime requirements first:

```bash
omarchy pkg aur add linux-wallpaperengine-git
omarchy pkg aur add aether
omarchy pkg add imagemagick zenity
```

Then install and enable the plugin:

```bash
omarchy plugin add https://github.com/priyeshbhawsar15/omawallpaper-manager.git --enable
```

Open **Wallpaper Controller** from the Omarchy menu under Style. Stopping the
renderer persists across automatic rotation and session restore; manually
cycling or selecting a wallpaper explicitly re-enables it. The background underneath
live/static wallpapers is an opaque pure-black PNG and remains black after stop.
The controller also keeps an opaque `#000000` background-layer surface on every
monitor, so a missing/transparent shell image or failed renderer cannot expose
the compositor's grey clear color. Static frames draw on that surface; live
renderer surfaces are launched above it. Disabling the plugin removes its surface.
The service polls DPMS/topology every two seconds and rebuilds live surfaces once
after four seconds of stable, powered-on outputs. `wallpaper-controller restore`
requests the same delayed recovery on unlock, including when the PID survived but
its surfaces are stale; duplicate requests are coalesced. Recovery does not rotate,
change the selection/timestamp/span groups, or override a saved stop. Failed
launches are not retried continuously; a new topology/wake or explicit restore
can retry. Helper commands are serialized with an advisory lock. Recovery state
lives in `~/.local/state/omarchy/wallpaper-controller/recovery.json`.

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
delete that state or your wallpaper files. To stop the renderer and remove the
installed helper before removal, run:

```bash
~/.config/omarchy/plugins/priyesh.wallpaper-controller/uninstall.sh
```

## Notes

- The plugin boots a small helper into `~/.local/bin` when Quickshell loads it.
- Static images are rendered independently for every connected monitor.
- Wallpaper Engine projects must be installed locally and readable by
  `linux-wallpaperengine`.
