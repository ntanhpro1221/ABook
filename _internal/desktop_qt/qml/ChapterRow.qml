import "UiStrings.js" as S
import QtQuick
import ABook

// Một hàng chương: tên và số chương ở trái, thời lượng ở cuối hàng,
// dấu đã nghe xong, vạch tiến độ chương dở dang, chương đang phát tô màu nhấn.
// Dùng ở trang sách, ngăn Chương và cột phải của Đang nghe. Hàng chưa có audio mở chữ chương qua màn gọi.
// `hasMenu` (trang sách): nút "…" ở cuối hàng (ChapterRow của listen/BookScreen.tsx) - chỉ hiện khi rê chuột vào hàng, khi có tiêu điểm hay khi
// menu của nó đang mở; chỗ của nó luôn giữ nên hàng không xô lệch. Bấm thì `menuRequested(nút)` (bảng nổi do trang sách dựng).
Interactive {
    id: root
    property string title: ""
    property string subtitle: ""
    property string length: ""
    property string status: ""
    property bool playable: true
    property bool done: false
    property bool current: false
    // Hàng của danh sách chương (DESIGN R1: list), chương đang phát là mục đang chọn.
    Accessible.role: Accessible.ListItem
    Accessible.name: fullTitle || title
    property real progress: 0
    property bool hasMenu: false
    property bool menuOpen: false
    property string fullTitle: ""
    // Trang sách, chương đang nạp: bấm dòng mở trình phát (chỗ dùng quyết), riêng icon đầu dòng phát / dừng (DESIGN.md L3b).
    property bool opensPlayer: false
    signal toggleRequested()
    signal menuRequested(Item anchor)
    readonly property real menuWidth: hasMenu ? 32 + Theme.s4 : 0
    // Cú bấm trúng nút "…": TapHandler của hàng cũng thấy cú bấm ấy (nút con nhận trước) - chỗ dùng bỏ qua `clicked` khi đúng (bấm "…" không
    // phát chương). Cờ chỉ sống tới hết lượt xử lý cú bấm này.
    property bool onMenuButton: false
    // Disabled pooled rows release pointer grabs/hover and cannot keep a menu
    // or keyboard focus attached to a different chapter on reuse.
    property bool pooled: false
    property int reuseGeneration: 0
    signal pooling()
    enabled: !pooled
    ListView.onPooled: {
        pooling()
        pooled = true
        ++reuseGeneration
        onMenuButton = false
        releaseFocus(root)
        Nav.hideTip(root)
    }
    ListView.onReused: {
        ++reuseGeneration
        onMenuButton = false
        pooled = false
    }
    function deferButtonReset() {
        const generation = reuseGeneration
        Later.call(root, function() { if (generation === root.reuseGeneration) root.onMenuButton = false })
    }
    function releaseFocus(item) {
        item.focus = false
        for (const child of item.children) releaseFocus(child)
    }
    // State transitions snap only at a recycle boundary. Live chapter changes
    // retain their normal fades; a new identity never inherits the old fade.
    states: State {
        name: "pooled"; when: root.pooled
        PropertyChanges { target: root; scale: 1 }
        PropertyChanges { target: fill; opacity: 0 }
        PropertyChanges { target: more; opacity: 0 }
        PropertyChanges { target: playReveal; progress: playReveal.shown ? 1 : 0 }
        PropertyChanges { target: vuReveal; progress: vuReveal.shown ? 1 : 0 }
        PropertyChanges { target: pausedReveal; progress: pausedReveal.shown ? 1 : 0 }
        PropertyChanges { target: toggleReveal; progress: toggleReveal.shown ? 1 : 0 }
        PropertyChanges { target: doneReveal; progress: doneReveal.shown ? 1 : 0 }
        PropertyChanges { target: detailReveal; progress: detailReveal.shown ? 1 : 0 }
        PropertyChanges { target: durationReveal; progress: durationReveal.shown ? 1 : 0 }
        PropertyChanges { target: moreReveal; progress: moreReveal.shown ? 1 : 0 }
        PropertyChanges { target: progressReveal; progress: progressReveal.shown ? 1 : 0 }
    }
    transitions: Transition {
        from: "pooled"; to: ""; reversible: true
        PropertyAction { target: root; property: "scale" }
        PropertyAction { targets: [fill, more]; property: "opacity" }
        PropertyAction { targets: [playReveal, vuReveal, pausedReveal, toggleReveal, doneReveal, detailReveal, durationReveal, moreReveal, progressReveal]; property: "progress" }
    }
    readonly property string headline: subtitle !== "" ? subtitle : title
    readonly property string detail: [subtitle !== "" ? title : "", status].filter(s => s !== "").join("\u00a0·\u00a0")
    implicitHeight: Math.max(56, Math.max(textColumn.implicitHeight, duration.implicitHeight) + 2 * Theme.s12)
    opacity: playable ? 1 : 0.55

    Rectangle {
        id: fill
        objectName: "chapterFill"
        anchors.fill: parent
        radius: Theme.radiusControl
        color: root.current ? Theme.accentSoft : Theme.text
        opacity: root.current ? 1 : (root.pressed && root.playable ? 0.10 : (root.hovered && root.playable ? 0.05 : 0))
        Behavior on opacity { NumberAnimation { duration: Theme.motionFast } }
    }
    Item {
        id: mark
        x: Theme.s12
        width: 20
        height: parent.height
        Icon { anchors.centerIn: parent; name: "play"; size: 16; color: Theme.text3; Reveal { id: playReveal; shown: !root.current && !root.done } }
        Vu { anchors.centerIn: parent; wanted: !root.pooled && root.current && (!root.opensPlayer || Player.playing); Reveal { id: vuReveal; shown: root.current && (!root.opensPlayer || Player.playing) } color: Theme.accent }
        Icon {
            anchors.centerIn: parent
            Reveal { id: pausedReveal; shown: root.current && root.opensPlayer && !Player.playing }
            name: "play"
            size: 16
            color: Theme.accentText
        }
        Interactive {
            objectName: "chapterToggle"
            Reveal { id: toggleReveal; shown: root.current && root.opensPlayer }
            anchors.centerIn: parent
            width: 32
            height: 32
            Accessible.role: Accessible.Button
            Accessible.name: Player.playing ? S.s_tam_dung_0_43ccbbf2(root.fullTitle) : S.s_nghe_0_42d1e966(root.fullTitle)
            onClicked: {
                root.onMenuButton = true
                root.deferButtonReset()
                root.toggleRequested()
            }
        }
        Icon {
            anchors.centerIn: parent
            Reveal { id: doneReveal; shown: !root.current && root.done }
            name: "check"
            Accessible.name: root.done ? S.s_da_nghe_1e0f8d88 : ""
            size: 16
            color: root.current ? Theme.accentText : Theme.success
        }
    }
    Column {
        id: textColumn
        x: mark.x + mark.width + Theme.s12
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width - x - Theme.s12 - root.menuWidth - (duration.visible ? duration.width + Theme.s16 : 0)
        spacing: 4
        Text {
            width: parent.width
            text: root.headline
            color: root.current ? Theme.accentText : Theme.text
            wrapMode: Text.Wrap
            font.pixelSize: Theme.sizeBodySmall
            font.weight: root.current ? Theme.weightMedium : Theme.weightRegular
        }
        Text {
            Reveal { id: detailReveal; shown: root.detail !== "" }
            width: parent.width
            text: root.detail
            color: Theme.text3
            wrapMode: Text.Wrap
            font.pixelSize: Theme.sizeCaption
        }
    }
    Text {
        id: duration
        objectName: "chapterDuration"
        Reveal { id: durationReveal; shown: root.status === "" && root.length !== "" }
        x: parent.width - width - Theme.s12 - root.menuWidth
        anchors.verticalCenter: parent.verticalCenter
        text: root.length
        color: Theme.text3
        horizontalAlignment: Text.AlignRight
        font.pixelSize: Theme.sizeCaption
    }
    IconButton {
        id: more
        objectName: "chapterMore"
        Reveal { id: moreReveal; shown: root.hasMenu }
        x: parent.width - width - Theme.s8
        anchors.verticalCenter: parent.verticalCenter
        implicitWidth: 32
        implicitHeight: 32
        icon: "ellipsis"
        iconSize: 16
        ink: Theme.text2
        hoverInk: Theme.text
        Accessible.name: S.s_them_tuy_chon_cho_0_82a2cf4d(root.fullTitle)
        opacity: root.hovered || more.hovered || more.activeFocus || root.menuOpen ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.motionFast } }
        onActivated: {
            root.onMenuButton = true
            root.deferButtonReset()
            root.menuRequested(more)
        }
    }
    Rectangle {
        objectName: "chapterProgress"
        Reveal { id: progressReveal; shown: root.progress >= Theme.progressFillMin && !root.done }
        x: Theme.s12 + 20 + Theme.s12
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 4
        width: (parent.width - x - Theme.s12 - root.menuWidth) * Math.min(1, root.progress)
        height: 2
        radius: height / 2
        color: Theme.accent
    }
}
