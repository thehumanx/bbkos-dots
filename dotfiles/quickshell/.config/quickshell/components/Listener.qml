import QtQuick
import Quickshell.Io

// A helper that runs as long as the shell and prints a line per event (udevadm monitor, inotifywait -m, ...). When it ends
// (its daemon restarted, it was killed, the program is missing) it is started again after 2 s, then 4, 8, ... up to 5 min;
// a run of a minute or more starts that over. `started` (Process) fires at each start: re-read the state there, events
// may have been missed in between.
Process {
    id: root

    property int _wait: 2000
    property double _since: 0
    property Timer _retry: Timer {
        interval: root._wait
        onTriggered: { root._wait = Math.min(root._wait * 2, 300000); root.running = true }
    }

    running: true
    onStarted: _since = Date.now()
    onRunningChanged: {
        if (running) return
        if (_since > 0 && Date.now() - _since >= 60000) _wait = 2000
        _since = 0
        _retry.restart()
    }
}
