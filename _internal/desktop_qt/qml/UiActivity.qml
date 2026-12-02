import QtQuick
import ABook

// Window visibility, not focus: an inactive visible window still needs updates.
QtObject {
    id: root
    property Item target: null
    property bool wanted: true
    property bool still: false
    property bool ready: false
    readonly property bool exposed: {
        for (let item = target; item; item = item.parent)
            if (!item.visible || item.opacity <= 0) return false
        return target !== null
    }
    readonly property bool running: wanted && !still && exposed && target.Window.window !== null
                                   && target.Window.visibility !== Window.Minimized && target.Window.visibility !== Window.Hidden
    signal resumed()
    onRunningChanged: if (ready && running) resumed()
    Component.onCompleted: { Keep.hold(root); ready = true }
}
