import "UiStrings.js" as S
import QtQuick
import ABook

// Navigation tabs keep their measured slots and fade an underline in place.
// labels/index/picked and the arrow/Home/End keyboard contract stay compatible.
Item {
    id: root
    property var labels: ["", ""]
    property int index: 0
    property string label: S.s_bang_8f805066
    Accessible.role: Accessible.PageTabList
    Accessible.name: label
    signal picked(int index)
    readonly property int count: labels.length
    // Chỗ và bề rộng của lựa chọn đang chọn: chính lựa chọn ấy báo lại mỗi khi nó đổi chỗ / đổi cỡ / được chọn
    property real thumbX: 0
    property real thumbW: 40
    property bool settled: false            // khối sáng chỉ trượt sau lần xếp đầu tiên
    Component.onCompleted: Later.call(root, function() { root.settled = true })
    property real stripEnd: 2               // mép phải lựa chọn cuối
    implicitWidth: stripEnd + 2
    onCountChanged: Later.call(root, function() {
        const last = tabs.itemAt(root.count - 1)
        if (last) root.stripEnd = last.x + last.width
    })
    implicitHeight: 36

    Repeater {
        id: tabs
        model: root.labels
        Interactive {
            id: tab
            required property int index
            required property var modelData
            readonly property string text: String(modelData === undefined || modelData === null ? "" : modelData)
            readonly property bool current: root.index === index
            // Các lựa chọn nối nhau từ mép trái: mỗi cái xếp sau cái trước, đổi cỡ thì đẩy cái sau; cái đang chọn báo chỗ cho khối sáng
            function place() {
                const before = index > 0 ? tabs.itemAt(index - 1) : null
                x = before ? before.x + before.width : 2
            }
            function sync() {
                if (current) { root.thumbX = x - 2; root.thumbW = width }
                if (index === root.count - 1) root.stripEnd = x + width
                const after = tabs.itemAt(index + 1)
                if (after) after.place()
            }
            y: 0
            onCurrentChanged: sync()
            onXChanged: sync()
            onWidthChanged: sync()
            Component.onCompleted: { place(); sync() }
            width: Math.max(40, metrics.advanceWidth + 2 * Theme.s12)
            height: root.height
            pressScaling: false
            Accessible.role: Accessible.PageTab
            Accessible.name: text
            Accessible.checkable: true
            Accessible.checked: current
            Accessible.selected: current
            activeFocusOnTab: current || activeFocus
            Keys.onPressed: event => {
                let next = -1
                if (event.key === Qt.Key_Left) next = (root.index + root.count - 1) % root.count
                else if (event.key === Qt.Key_Right) next = (root.index + 1) % root.count
                else if (event.key === Qt.Key_Home) next = 0
                else if (event.key === Qt.Key_End) next = root.count - 1
                if (next >= 0) { root.picked(next); tabs.itemAt(next).forceActiveFocus(); event.accepted = true }
            }
            ringRadius: Theme.radiusControl - 2
            onClicked: root.picked(index)
            Rectangle {
                x: Theme.s12
                y: tab.height - 2
                width: Math.max(0, tab.width - 2 * Theme.s12)
                height: 2
                color: Theme.accentText
                opacity: tab.current ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.motionFast } }
            }
            TextMetrics { id: metrics; text: tab.text; font.pixelSize: Theme.sizeBodySmall; font.weight: Theme.weightMedium }
            Text {
                anchors.centerIn: parent
                text: tab.text
                color: tab.current ? Theme.text : Theme.accentText
                font.pixelSize: Theme.sizeBodySmall
                font.weight: tab.current ? Theme.weightMedium : Theme.weightRegular
            }
        }
    }
}
