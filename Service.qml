import Quickshell
import Quickshell.Io
import QtQuick

// Omarchy's engine (OWE) draws the wallpaper. This service restores the
// saved choice at startup, watches the wallpaper folders and runs the
// rotation timer.
Item {
  id: root
  property var active: ({ kind: "none" })
  readonly property string pluginDir: Qt.resolvedUrl(".").toString().replace(/^file:\/\//, "")

  function refreshActive() { if (!activeProcess.running) activeProcess.running = true }

  // `omarchy plugin add` only installs the QML files. Bootstrap the optional
  // command-line helper and menu entry the first time the service is loaded.
  Process {
    id: bootstrapProcess
    command: ["bash", root.pluginDir + "/install.sh"]
    running: true
    onExited: {
      restoreProcess.running = true
      root.refreshActive()
    }
  }
  Process {
    id: restoreProcess
    command: ["wallpaper-controller", "restore"]
    onExited: root.refreshActive()
  }
  Process {
    id: activeProcess
    command: ["wallpaper-controller", "active"]
    stdout: StdioCollector { onStreamFinished: { try { root.active = JSON.parse(text) } catch (error) {} } }
  }
  Process {
    id: dueProcess
    command: ["wallpaper-controller", "due"]
    onExited: root.refreshActive()
  }
  // Probes files new to the watched folders and makes their posters, so they
  // join the rotation and show in the picker without any other step.
  Process {
    id: scanProcess
    command: ["wallpaper-controller", "scan"]
  }
  Timer {
    interval: 60000
    repeat: true
    running: true
    triggeredOnStart: true
    onTriggered: {
      if (!scanProcess.running) scanProcess.running = true
      if (!dueProcess.running) dueProcess.running = true
    }
  }
}
