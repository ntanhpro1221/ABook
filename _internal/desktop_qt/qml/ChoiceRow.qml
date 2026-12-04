import QtQuick
import ABook

// Hàng lựa chọn (ChoiceRow của shared/ui.tsx): chữ trơn 14/500, mục đang chọn đậm màu thường + gạch chân hổ phách 2 px trượt giữa các mục
// (SlidingIndicator "line"); mục khác mực phụ, rê chuột thì đậm lên. Cách 24 ngang / 4 dọc, tự xuống hàng khi hẹp; nhãn không bao giờ cắt.
// Mũi tên trái / phải đổi lựa chọn như radiogroup.
Item {
    id: root
    property var options: []          // [{value, label}]
    property var value: ""
    property string label: ""
    property int itemRevision: 0
    signal picked(var value)
    readonly property int currentIndex: {
        for (let i = 0; i < options.length; ++i) if (String(options[i].value) === String(value)) return i
        return -1
    }
    implicitWidth: {
        // Repeater.count can change before asynchronous delegates exist.
        // Measure the model so the initial zero width cannot become permanent.
        const font = metrics.font
        return options.reduce((sum, option, index) => sum + Math.max(32, Math.ceil(metrics.advanceWidth(String(option.label)))) + (index ? 24 : 0), 0)
    }
    FontMetrics { id: metrics; font.family: Theme.family; font.pixelSize: Theme.sizeBodySmall; font.weight: Theme.weightBold }
    implicitHeight: flow.implicitHeight
    width: implicitWidth
    Accessible.role: Accessible.RadioButton
    Accessible.name: label
    opacity: enabled ? 1 : 0.5

    function step(direction) {
        if (!options.length) return
        const next = Math.max(0, Math.min(options.length - 1, (currentIndex < 0 ? 0 : currentIndex) + direction))
        if (next !== currentIndex) root.picked(options[next].value)
        const it = repeater.itemAt(next)
        if (it) it.forceActiveFocus(Qt.TabFocusReason)
    }

    Flow {
        id: flow
        width: root.width
        spacing: 24
        Repeater {
            id: repeater
            onItemAdded: ++root.itemRevision
            onItemRemoved: ++root.itemRevision
            model: root.options
            Interactive {
                id: choice
                required property var modelData
                required property int index
                readonly property bool selected: index === root.currentIndex
                implicitWidth: Math.max(32, Math.ceil(metrics.advanceWidth(String(modelData.label))))
                width: Math.min(implicitWidth, root.width)
                height: Math.max(40, word.height + 8)
                activeFocusOnTab: selected || (root.currentIndex < 0 && index === 0) || activeFocus
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.label
                Accessible.checked: selected
                onClicked: root.picked(modelData.value)
                Keys.onRightPressed: root.step(1)
                Keys.onLeftPressed: root.step(-1)
                Keys.onDownPressed: root.step(1)
                Keys.onUpPressed: root.step(-1)
                Text {
                    id: word
                    width: parent.width
                    anchors.verticalCenter: parent.verticalCenter
                    text: choice.modelData.label
                    wrapMode: Text.Wrap
                    horizontalAlignment: Text.AlignHCenter
                    font.pixelSize: Theme.sizeBodySmall
                    font.family: Theme.family
                    font.weight: choice.selected ? Theme.weightBold : Theme.weightMedium
                    color: choice.selected || choice.hovered ? Theme.text : Theme.accentText
                    Behavior on color { ColorAnimation { duration: Theme.motionMedium } }
                }
            }
        }
    }
    // Gạch chân của mục đang chọn: trượt (x, bề ngang) khi đổi mục; giảm chuyển động thì nhảy, chỉ mờ.
    Rectangle { id: rectangleItem;
        // Count can precede asynchronous delegates; itemAt has no change signal.
        readonly property Item target: { root.itemRevision; return root.currentIndex >= 0 ? repeater.itemAt(root.currentIndex) : null }
        Reveal { shown: rectangleItem.target !== null }
        x: target ? target.x : 0
        y: target ? target.y + target.height - height : 0
        width: target ? target.width : 0
        height: 2
        color: Theme.accent
        Behavior on x { enabled: !Theme.reduceMotion; NumberAnimation { duration: Theme.motionMedium; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard } }
        Behavior on width { enabled: !Theme.reduceMotion; NumberAnimation { duration: Theme.motionMedium; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard } }
    }
}
