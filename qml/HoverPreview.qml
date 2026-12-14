// The small window that plays 8 seconds of the video under the mouse in File Explorer (hover.py).
import QtQuick
import QtMultimedia

Rectangle {
    id: root
    color: "#000000"

    signal ready()                   // the first frame is there: hover.py shows the window
    property url fileUrl
    property real startMs: 0
    property bool announced: false
    property bool jumped: false
    readonly property real segmentMs: 8000

    function start() {
        announced = false
        jumped = false
        startMs = 0
        player.source = fileUrl
        player.play()
        fallback.restart()
    }
    function stop() {
        fallback.stop()
        player.stop()
        player.source = ""
        announced = false
    }
    function announce() {
        if (!announced) {
            announced = true
            fallback.stop()
            ready()
        }
    }

    // if the jump into the video takes long, show the preview anyway
    Timer { id: fallback; interval: 2000; onTriggered: if (player.playbackState === MediaPlayer.PlayingState) root.announce() }
    function clock(ms) {
        var t = Math.max(0, Math.floor(ms / 1000)), h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = t % 60
        var two = function(n) { return (n < 10 ? "0" : "") + n }
        return h > 0 ? h + ":" + two(m) + ":" + two(s) : m + ":" + two(s)
    }

    MediaPlayer {
        id: player
        videoOutput: video
        audioOutput: AudioOutput { muted: true }
        // Longer videos skip the start, which is often black or shaky. The jump has to wait until playback is
        // really running (BufferedMedia); a jump made while the video is still loading is ignored.
        onMediaStatusChanged: {
            if (mediaStatus === MediaPlayer.BufferedMedia && !root.jumped && duration > 0) {
                root.jumped = true
                root.startMs = duration > 20000 ? Math.round(duration * 0.2) : 0
                if (root.startMs > 0)
                    setPosition(root.startMs)
            }
        }
        onPositionChanged: {
            if (!root.announced && root.jumped && playbackState === MediaPlayer.PlayingState
                    && position > 0 && position >= root.startMs - 100)
                root.announce()
            if (root.jumped && duration > 0 && position >= Math.min(duration - 250, root.startMs + root.segmentMs))
                setPosition(root.startMs)          // play the same 8 seconds again while the mouse stays
        }
    }

    VideoOutput {
        id: video
        anchors.fill: parent
        fillMode: VideoOutput.PreserveAspectFit
    }

    // how far into the 8 seconds the preview is
    Rectangle {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        height: 3
        color: "#0099ff"
        width: parent.width * Math.max(0, Math.min(1, (player.position - root.startMs)
                                                   / Math.max(1, Math.min(root.segmentMs, player.duration - root.startMs))))
    }

    // the video's length, like on YouTube thumbnails
    Rectangle {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 7
        visible: player.duration > 0 && root.width >= 160
        width: length.implicitWidth + 10
        height: length.implicitHeight + 4
        radius: 4
        color: "#cc000000"
        Text {
            id: length
            anchors.centerIn: parent
            text: root.clock(player.duration)
            color: "#ffffff"
            font.pixelSize: 11
            font.family: "Segoe UI"
        }
    }

    // a thin frame in the ET Player blue
    Rectangle {
        anchors.fill: parent
        color: "transparent"
        border.color: "#0099ff"
        border.width: 1
    }
}
