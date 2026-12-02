import "UiStrings.js" as S
import QtQuick
import ABook
import "TextWrap.js" as TextWrap

// Hộp thoại giữa màn (DESIGN 6: thường <= 560; Thêm / Sửa sách theo khổ ở 5.5): nền --panel, viền --line, bo 20, đệm 24,
// bóng lớp nổi. Đầu hộp: tên 18 đậm + mô tả 14 mực phụ, nút ✕ ("Đóng") ở góc. Thân cuộn trong hộp khi cao hơn cửa sổ (mép còn nội dung thì
// mờ dần), chân hộp (`footer`) tách khỏi thân bằng vạch, luôn thấy. Mở: nổi lên 10 px + phóng từ 96 % trong motionMedium (decelerate), nền
// mờ --scrim; đóng ngược lại trong motionMediumOut. Giảm chuyển động: chỉ mờ. Là một lớp của ngăn xếp Back; trang con trong hộp (tìm bìa...)
// tự mở lớp riêng của nó nên Back đóng trang con trước rồi mới tới hộp. Đóng thì trả tiêu điểm về chỗ đã mở hộp.
// Lớp: là WindowLayer, tức tự dời lên gốc cửa sổ nên z 70 luôn trên mọi màn, thanh bên và dải tiêu đề, dù khai báo ở đâu.
WindowLayer {
    id: root
    baseZ: 70
    property bool open: false
    property string title: ""
    property string description: ""
    property real panelWidth: 512           // max-w-lg; hộp rộng hơn đặt 560
    Behavior on panelWidth {
        NumberAnimation { duration: Theme.reduceMotion ? 0 : Theme.motionMedium; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
    }
    property bool dismissable: true         // false: bấm ra ngoài không đóng (đang chạy việc không huỷ được)
    property var opener: null
    readonly property bool contentAlive: open || shown > 0
    property int lifetimeGeneration: 0
    property bool _exitPending: false
    signal exitFinished()
    onOpenChanged: {
        const generation = ++lifetimeGeneration
        _exitPending = !open
        if (!open && shown === 0) Later.call(root, function() { root._finishExit(generation) })
    }
    function _finishExit(generation) {
        if (generation !== lifetimeGeneration || open || shown !== 0 || !_exitPending) return
        _exitPending = false
        exitFinished()
    }
    property real shown: open ? 1 : 0
    default property alias content: body.data
    property alias footer: footerBox.data
    readonly property bool hasFooter: footerBox.children.length > 0 && footerBox.childrenRect.height > 0
    readonly property real bodyWidth: panel.width - 48
    readonly property alias scroll: scroll
    signal closed()
    onShownChanged: if (shown === 0) _finishExit(lifetimeGeneration)
    visible: shown > 0
    enabled: open

    function show() {
        if (open) return
        // Hidden positioners have not necessarily received a polish pass.
        // Resolve their implicit heights before the first visible fade frame;
        // otherwise a reduced-motion dialog recenters during its entrance.
        body.ensurePolished()
        heading.ensurePolished()
        footerBox.ensurePolished()
        panel.ensurePolished()
        opener = Window.window ? Window.window.activeFocusItem : null
        open = true
        Nav.openLayer(root)
        forceActiveFocus(Qt.TabFocusReason)
        scroll.contentY = 0
        Later.call(root, function() {
            if (!root.open) return
            const actions = []
            const collect = function(item) {
                if (item && item.kind !== undefined && item.text !== undefined) actions.push(item)
                for (const child of item.children || []) collect(child)
            }
            collect(footerBox)
            if (actions.some(action => action.kind === "danger")) {
                const cancel = actions.find(action => action.kind !== "danger" && action.enabled && action.visible)
                if (cancel) cancel.forceActiveFocus(Qt.TabFocusReason)
            }
        })
    }
    // Back, ✕, bấm ra ngoài: cùng một đường. `keepOpen()` (tuỳ) trả true thì hộp ở lại - nó tự lùi một bậc bên trong (đóng trang con,
    // huỷ hỏi lại...). dismiss(): đóng thẳng, không hỏi.
    property var keepOpen: null
    function close() {
        if (!open) return
        if (keepOpen && keepOpen()) return
        dismiss()
    }
    function dismiss() {
        if (!open) return
        open = false
        Nav.closedLayer(root)
        if (opener && opener.forceActiveFocus) opener.forceActiveFocus(Qt.BacktabFocusReason)
        opener = null
        root.closed()
    }
    function containsItem(item) { for (let node = item; node; node = node.parent) if (node === root) return true; return false }
    Component.onDestruction: Nav.closedLayer(root)

    Behavior on shown {
        NumberAnimation {
            duration: Theme.reduceMotion ? Math.min(120, Theme.motionReduced) : (root.open ? Theme.motionMedium : Theme.motionMediumOut)
            easing.type: Easing.BezierSpline
            easing.bezierCurve: root.open ? Theme.easeDecelerate : Theme.easeAccelerate
        }
    }
    Rectangle { anchors.fill: parent; color: Theme.scrim; opacity: root.shown }
    Backdrop { onDismissed: if (root.dismissable) root.close() }      // bấm ra ngoài: chỉ đóng (nếu được), không tới thứ nằm dưới

    FloatingPanel {
        id: panel
        objectName: "modalPanel"
        width: Math.max(0, Math.min(root.panelWidth, root.width - 32))
        height: Math.min(Math.max(root.height * 0.9, 0), Math.max(0, root.height - 32), heading.height + 16 + body.implicitHeight + footerArea.height + 48)
        x: (root.width - width) / 2
        y: (root.height - height) / 2 + (Theme.reduceMotion ? 0 : 10 * (1 - root.shown))
        scale: Theme.reduceMotion ? 1 : 0.96 + 0.04 * root.shown
        opacity: root.shown

        TapShield { holdsWheel: true }      // bấm trong hộp không đóng, không lọt xuống dưới; mọi nút trong hộp tự giữ riêng cú bấm (Interactive)
        Shadow { radius: Theme.radiusSheet }      // bóng chung của lớp nổi (DESIGN 5.5)
        Rectangle { anchors.fill: parent; radius: Theme.radiusSheet; color: Theme.panel; border.width: 1; border.color: Theme.line }

        Column {
            id: heading
            x: 24
            y: 24
            width: Math.max(0, Math.min(640, panel.width - 48 - 44 - 16 + 17))     // chừa nút ✕ (mực ✕ thẳng mép nội dung bên phải)
            spacing: 4
            Text { width: parent.width; text: TextWrap.pretty(root.title); color: Theme.text; wrapMode: Text.Wrap; font.pixelSize: Theme.sizeSection; font.weight: Theme.weightBold }
            Text { id: textItem; width: parent.width; text: root.description; Reveal { shown: textItem.text !== "" } color: Theme.text2; wrapMode: Text.Wrap; font.pixelSize: Theme.sizeBodySmall }
        }
        IconButton {
            id: closeButton
            objectName: "modalClose"
            x: panel.width - 24 - width + 17
            y: 24 - 12
            width: 44
            height: 44
            icon: "x"
            iconSize: 20
            ink: Theme.text3
            hoverInk: Theme.text
            tip: S.s_dong_5d54c2a1
            Accessible.name: S.s_dong_5d54c2a1
            onActivated: root.close()
        }
        Flickable {
            id: scroll
            x: 20
            y: heading.y + Math.max(heading.height, 20) + 16
            width: Math.max(0, panel.width - 40)
            height: Math.max(0, panel.height - y - 24 - footerArea.height)
            contentWidth: width
            contentHeight: body.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column { id: body; x: 4; width: Math.max(0, scroll.width - 8); spacing: 16 }
            SmoothWheel { flick: scroll }
        }
        ScrollEdges { target: scroll; color: Theme.panel; x: scroll.x; y: scroll.y; width: scroll.width; height: scroll.height }
        Scrollbar { target: scroll }
        Item {
            id: footerArea
            x: 24
            width: Math.max(0, panel.width - 48)
            y: panel.height - 24 - height
            height: root.hasFooter ? footerBox.childrenRect.height + 32 : 0
            Rectangle { y: 16; width: parent.width; height: 1; color: Theme.line; Reveal { shown: root.hasFooter }}
            Item { id: footerBox; y: 32; width: parent.width; height: childrenRect.height }
        }
    }
    // Tiêu điểm bàn phím ở trong hộp: Tab ra ngoài thì quay về đầu hộp.
    Keys.onTabPressed: event => {
        const current = Window.window ? Window.window.activeFocusItem : null
        const next = current ? current.nextItemInFocusChain() : null
        if (!next || !root.containsItem(next)) { closeButton.forceActiveFocus(Qt.TabFocusReason); event.accepted = true }
        else event.accepted = false
    }
}
