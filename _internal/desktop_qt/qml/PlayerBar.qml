import "UiStrings.js" as S
import QtQuick
import ABook
import "TextWrap.js" as TextWrap

// Thanh phát ở đáy khung nội dung (chỉ khi có sách đang nạp). Bìa nhỏ · tên sách · tên chương (xuống dòng, thanh cao lên) · lùi 15 s · phát / dừng · tới 15 s.
// Tiến độ là đường mảnh ở mép trên thanh: rê chuột thì dày lên và hiện giờ ở chỗ con trỏ, bấm hay kéo là tua. Tốc độ, hẹn giờ, nhạc nền, giọng KHÔNG ở đây.
// Bấm vào thanh (ngoài các nút) mở S.s_dang_nghe_9310d8cf: bìa nhỏ lớn dần thành bìa lớn (NowPlaying.qml).
Item {
    id: root
    property alias thumb: thumb
    property alias chapterLabel: chapterLabel
    property alias bookLabel: subtitle.bookLabel
    property alias playButton: playButton
    property bool sharedShown: true
    /// Phần chữ + nút mờ dần khi S.s_dang_nghe_9310d8cf mở ra (0..1 = còn thấy).
    property real contentOpacity: 1
    property real contentShift: 0
    /// Bìa nhỏ ẩn khi bìa lớn của Đang nghe đã thế chỗ nó.
    property bool thumbShown: true
    signal settingsRequested(string group)
    Accessible.role: Accessible.Pane
    Accessible.name: S.s_trinh_phat_9270993d
    readonly property real transportHeight: Math.max(84, Math.max(titles.implicitHeight, thumb.height) + 2 * Theme.s12)
    readonly property real natural: transportHeight + alerts.height
    property real appear: Player.loaded ? 1 : 0
    signal openRequested()
    signal bookRequested()
    property int voiceAlertGeneration: 0
    function cancelVoiceAlert() { ++voiceAlertGeneration; voice.dismiss(); Nav.closedLayer(voiceAlertPending) }
    QtObject {
        id: voiceAlertPending
        Component.onCompleted: Keep.hold(voiceAlertPending)
        function close() { root.cancelVoiceAlert() }
        function dismiss() { root.cancelVoiceAlert() }
    }
    function voiceFromAlert() {
        const generation = ++voiceAlertGeneration
        const book = Player.bookId
        root.openRequested()
        Nav.closedLayer(voiceAlertPending)
        Nav.openLayer(voiceAlertPending)
        voice.ensure(function(owner) {
            Nav.closedLayer(voiceAlertPending)
            if (generation === root.voiceAlertGeneration && Player.loaded && Player.bookId === book)
                owner.fromAlert()
        })
    }
    Component.onDestruction: cancelVoiceAlert()
    Listen {
        target: Player
        function onBookChanged() { root.cancelVoiceAlert(); more.dismiss(); sleep.dismiss(); music.dismiss(); output.dismiss(); audioFx.dismiss() }
        function onLoadedChanged() {
            if (!Player.loaded) { root.cancelVoiceAlert(); more.close(); sleep.close(); music.close(); output.close(); audioFx.close() }
        }
    }

    height: Math.round(natural * appear)
    visible: height > 0
    Behavior on appear {
        NumberAnimation {
            duration: Theme.reduceMotion ? Theme.motionReduced : (Player.loaded ? Theme.motionMedium : Theme.motionMediumOut)
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Player.loaded ? Theme.easeDecelerate : Theme.easeAccelerate
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.panel
        Rectangle { width: parent.width; height: 1; color: Theme.line }
    }

    // Vùng bấm mở S.s_dang_nghe_9310d8cf: bìa + chữ (không phủ lên nút phát)
    Interactive {
        id: openArea
        x: 0
        y: alerts.height + 6
        width: transport.x - Theme.s16
        height: root.transportHeight - 6
        pressScaling: false
        ringRadius: 0
        ringMargin: -2
        Accessible.name: S.s_mo_man_hinh_dang_nghe_2426b4ad
        Rectangle {
            anchors.fill: parent
            color: Theme.text
            opacity: openArea.pressed ? 0.06 : (openArea.hovered ? 0.03 : 0)
            Behavior on opacity { NumberAnimation { duration: Theme.motionFast } }
        }
        onClicked: if (!subtitle.tappedBook) root.openRequested()
    }

    Item {
        id: contents
        width: parent.width; height: root.transportHeight; y: alerts.height
        opacity: root.contentOpacity
        transform: Translate { y: root.contentShift }

        CoverView {
            id: thumb
            x: Theme.margin
            anchors.verticalCenter: parent.verticalCenter
            width: 44
            height: Math.round(width * Theme.coverRatio)
            coverKey: Player.coverKey
            title: Player.bookTitle
            radius: Theme.radiusControl
            opacity: root.thumbShown ? 1 : 0
        }
        Column {
            id: titles
            x: thumb.x + thumb.width + Theme.s16
            anchors.verticalCenter: parent.verticalCenter
            width: transport.x - Theme.s24 - x
            spacing: 4
            MarqueeLine {
                id: chapterLabel
                objectName: "barChapterTitle"
                width: parent.width
                text: TextWrap.keepDots([Player.chapterTitle, Player.chapterSubtitle].filter(s => s !== "").join("\u00a0·\u00a0"))
                color: Theme.text
                baseSize: Theme.sizeBodySmall
                weight: Theme.weightMedium
                opacity: root.sharedShown ? 1 : 0
            }
            PlayerSubtitle {
                id: subtitle
                width: parent.width
                opacity: root.sharedShown ? 1 : 0
                onBookRequested: root.bookRequested()
            }
        }
        Row {
            id: transport
            anchors.right: parent.right
            anchors.rightMargin: Theme.margin
            anchors.verticalCenter: parent.verticalCenter
            spacing: Theme.s8
            SkipButton { forward: false; anchors.verticalCenter: parent.verticalCenter }
            IconButton {
                id: deviceButton; objectName: "barDevices"; icon: "cast"; tip: S.s_phat_tren_681e16e1
                anchors.verticalCenter: parent.verticalCenter
                onActivated: output.show()
            }
            PlayButton { id: playButton; size: 44; anchors.verticalCenter: parent.verticalCenter; opacity: root.sharedShown ? 1 : 0 }
            SkipButton { forward: true; anchors.verticalCenter: parent.verticalCenter }
            IconButton {
                icon: "picture-in-picture-2"; tip: S.s_cua_so_mini_65edeb9b
                enabled: Player.loaded
                anchors.verticalCenter: parent.verticalCenter
                onActivated: Nav.windowMode.enter()
            }
            IconButton { id: moreButton; objectName: "barMore"; icon: "ellipsis"; tip: S.s_them_tuy_chon_a0b4bb6e; anchors.verticalCenter: parent.verticalCenter; onActivated: more.toggle() }
        }
    }

    // Đường tiến độ ở mép trên (vùng bấm cao 12 px, đường nằm đúng mép)
    SeekBar {
        compact: true
        x: 0
        y: -6
        width: parent.width
        height: 12
        z: 2
    }
    Column {
        id: alerts; x: Theme.margin; width: parent.width - 2 * Theme.margin
        PlayerFade { width: parent.width }
        PlayerAlert { width: parent.width; onVoiceRequested: root.voiceFromAlert(); onSettingsRequested: root.settingsRequested("voice") }
    }
    // Bảng nổi của nút "…": Popover tự đặt ở gốc cửa sổ nên phủ cả bề mặt nội dung, Back / tiêu điểm khớp với các bảng của NowPlaying
    component DeferredPopup: LazyPopup {
        id: deferred
        QtObject {
            id: pendingLayer
        Component.onCompleted: Keep.hold(pendingLayer)
            function close() { deferred.close() }
            function dismiss() { deferred.dismiss() }
        }
        onOpenChanged: {
            Nav.closedLayer(pendingLayer)
            if (open && !ready) Nav.openLayer(pendingLayer)
        }
        onReadyChanged: if (ready) Nav.closedLayer(pendingLayer)
        Component.onDestruction: Nav.closedLayer(pendingLayer)
    }
    DeferredPopup {
        id: more; objectName: "barMoreMenu"
        sourceComponent: Popover {
        anchorItem: moreButton; panelWidth: 320
        Column {
            width: parent.width
            MenuRow { width: parent.width; text: S.s_copy_c1303271503d; value: S.s_copy_cc27613e0895; icon: "sliders-horizontal"; onClicked: { more.close(); audioFx.show() } }
            MenuRow { width: parent.width; text: S.s_hen_gio_39d9ca26; icon: "moon"; onClicked: { more.close(); sleep.show() } }
            MenuRow { width: parent.width; text: S.s_chuong_truoc_4750f9e9; icon: "skip-back"; onClicked: { more.close(); Player.previous() } }
            MenuRow { width: parent.width; text: S.s_chuong_sau_17d1bd20; icon: "skip-forward"; onClicked: { more.close(); Player.next() } }
            MenuRow { width: parent.width; text: S.s_giong_doc_11f2548d; icon: "audio-lines"; Reveal { shown: Player.speaking && Api.voiceList.length > 0 } onClicked: { more.close(); voice.show() } }
            MenuRow { width: parent.width; text: S.s_mo_man_hinh_dang_nghe_2426b4ad; icon: "maximize-2"; onClicked: { more.close(); root.openRequested() } }
            MenuRow { objectName: "barClose"; width: parent.width; text: S.s_dong_trinh_phat_8a833838; icon: "x"; onClicked: { more.close(); Player.close() } }
            MenuRow { objectName: "barOutput"; width: parent.width; text: S.s_phat_tren_681e16e1; icon: "cast"; onClicked: { more.close(); output.show() } }
        }
        }
    }
    DeferredPopup { id: sleep; sourceComponent: SleepPopover { anchorItem: moreButton } }
    DeferredPopup { id: music; sourceComponent: MusicPopover { anchorItem: moreButton } }
    DeferredPopup { id: voice; sourceComponent: PlayerVoicePopover { anchorItem: moreButton; onSettingsRequested: root.settingsRequested("voice") } }
    DeferredPopup { id: output; sourceComponent: OutputPopover { anchorItem: deviceButton } }
    DeferredPopup { id: audioFx; sourceComponent: Popover { closeGuard: action => audioSettings.requestClose(action); anchorItem: moreButton; panelWidth: 360; maxHeight: 760; AudioFxPanel { id:audioSettings; openMusic: () => { audioFx.close(); music.show() } } } }
}
