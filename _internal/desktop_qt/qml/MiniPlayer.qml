import "UiStrings.js" as S
import QtQuick
import ABook
import "TextWrap.js" as TextWrap

// Cùng bìa và nút của trình phát. Tên sách / tên chương mỗi thứ MỘT dòng cố định (MarqueeLine: thu cỡ rồi chạy chữ, không "…"): cửa sổ cao
// không đổi theo tên, bìa và nút phát không bao giờ dời.
Rectangle {
    id: root
    property var windowMode: null
    // Main owns the surface opacity; consume the same clock for interaction.
    // Applying opacity again here would square the crossfade.
    enabled: !windowMode || (!windowMode.transitioning && (windowMode.miniOpacity === undefined || windowMode.miniOpacity > 0))
    // Khi lấp cả cửa sổ: cửa sổ tự là tấm (Windows 11 tự bo góc cửa sổ), tấm vuông không viền - bo thêm thì lộ nền cửa sổ ở góc.
    property bool framed: true
    property string bookTitle: Player.bookTitle
    property string chapterTitle: Player.chapterTitle
    readonly property bool expanded: Theme.widthClass(width) >= 1
    property real wideT: expanded ? 1 : 0
    Behavior on wideT {
        NumberAnimation { duration: Theme.reduceMotion ? 0 : Theme.motionMedium; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
    }
    readonly property real naturalHeight: Math.max(112, details.y + details.implicitHeight + 12,
                                                playback.y + playback.height + 12)
    implicitWidth: 360
    implicitHeight: naturalHeight
    color: Theme.panel
    radius: framed ? Theme.radiusSheet : 0
    border.color: Theme.line
    border.width: framed ? 1 : 0
    MouseArea {
        anchors.fill: parent
        onPressed: if (root.windowMode) root.windowMode.window.startSystemMove()
    }
    CoverView {
        id: cover
        objectName: "miniCover"
        x: 12; y: 12
        height: 88; width: height / Theme.coverRatio
        radius: Theme.radiusCover
        coverKey: Player.coverKey
        title: root.bookTitle
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: if (root.windowMode) root.windowMode.expand()
            onDoubleClicked: if (root.windowMode) root.windowMode.expand()
        }
    }
    Row {
        id: tools
        anchors.right: parent.right; anchors.rightMargin: 8
        y: 4
        IconButton {
            objectName: "miniPin"
            width: 32; height: 32; iconSize: 16
            icon: root.windowMode && !root.windowMode.pinned ? "pin-off" : "pin"
            tip: S.s_ghim_tren_cung_2407176d
            onActivated: if (root.windowMode) root.windowMode.pinned = !root.windowMode.pinned
        }
        IconButton {
            objectName: "miniExpand"
            width: 32; height: 32; iconSize: 16
            icon: "maximize-2"; tip: S.s_mo_rong_65e38618
            onActivated: if (root.windowMode) root.windowMode.expand()
        }
    }
    Column {
        id: details
        objectName: "miniDetails"
        x: cover.x + cover.width + 12
        y: 36
        width: Math.min(640, root.width - x - 12 - (playback.width + Theme.s24) * Math.min(1, root.wideT * 2))
        spacing: 4
        MarqueeLine {
            objectName: "miniBookTitle"
            width: parent.width; text: root.bookTitle
            color: Theme.text; baseSize: Theme.sizeBody; weight: Theme.weightBold
        }
        MarqueeLine {
            objectName: "miniChapterTitle"
            width: parent.width; text: root.chapterTitle
            color: Theme.text2; baseSize: Theme.sizeCaption
        }
    }
    Row {
        id: playback
        objectName: "miniPlayback"
        x: Math.min(root.width - width - 12,
                    details.x + (details.width + Theme.s24) * Math.min(1, root.wideT * 2))
        y: details.y + (details.height + Theme.s4) * (1 - Math.max(0, root.wideT * 2 - 1))
        spacing: Theme.s8
        SkipButton { objectName: "miniBack"; forward: false; tip: S.s_lui_0_giay_718bdd89(Player.skipSeconds) }
        PlayButton { objectName: "miniPlay"; size: 40; tip: Player.buffering ? S.s_buffering : Player.playing ? S.s_tam_dung_67635815 : S.s_phat_343e7e48 }
        IconButton { id: deviceButton; objectName: "miniDevices"; icon: "cast"; tip: S.s_phat_tren_681e16e1; onActivated: output.show() }
        SkipButton { objectName: "miniForward"; forward: true; tip: S.s_toi_0_giay_84234225(Player.skipSeconds) }
    }
    SeekBar {
        objectName: "miniSeek"
        compact: true; lineHeight: 3; bottomAligned: true
        x: Theme.radiusSheet; width: parent.width - 2 * x
        anchors.bottom: parent.bottom
        height: 12
    }
    LazyPopup {
        id: output
        QtObject {
            id: pendingOutput
        Component.onCompleted: Keep.hold(pendingOutput)
            function close() { output.close() }
            function dismiss() { output.dismiss() }
        }
        onOpenChanged: {
            Nav.closedLayer(pendingOutput)
            if (open && !ready) Nav.openLayer(pendingOutput)
        }
        onReadyChanged: if (ready) Nav.closedLayer(pendingOutput)
        Component.onDestruction: Nav.closedLayer(pendingOutput)
        sourceComponent: OutputPopover { anchorItem: deviceButton }
    }
    Listen {
        target: Player
        function onBookChanged() { output.dismiss() }
        function onLoadedChanged() { if (!Player.loaded) output.dismiss() }
    }
}
