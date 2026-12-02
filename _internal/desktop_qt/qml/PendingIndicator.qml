import QtQuick
import ABook

Item {
    id: root
    property bool pending: false
    property bool shown: false
    property int delayMs: 180
    property color color: Theme.accentText
    implicitWidth: 20
    implicitHeight: 20
    function refresh() {
        delay.stop()
        shown = pending && delayMs <= 0
        if (pending && !shown) delay.start()
    }
    onPendingChanged: refresh()
    onDelayMsChanged: refresh()
    Component.onCompleted: refresh()
    Timer { id: delay; interval: Math.max(0,root.delayMs); onTriggered: root.shown = root.pending }
    UiActivity { id: activity; target: glyph; wanted: root.pending && root.shown; still: Theme.reduceMotion }
    Icon {
        id: glyph
        objectName: "pendingGlyph"
        anchors.centerIn: parent; name: "loader-circle"; color: root.color; size: Math.min(root.width, root.height)
        opacity: root.shown ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.reduceMotion ? Math.min(120,Theme.motionReduced) : root.shown ? Theme.motionFast : Theme.motionFastOut } }
        RotationAnimator on rotation { from: 0; to: 360; loops: Animation.Infinite; duration: Theme.spinMs; running: activity.running }
    }
}
