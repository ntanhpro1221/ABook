import "UiStrings.js" as S
import QtQuick
import ABook
import "MusicLibraryLogic.js" as Logic
import "TextWrap.js" as TextWrap
import "SizeFormat.js" as Size

// Màn "Nhạc" (ui/src/music/MusicScreen.tsx; DESIGN.md §7 "Nhạc"): "Đã lưu" (bài đã lưu + đã tải để nghe không mạng, rồi "Nhạc của tôi")
// và "Kho nhạc" (tìm bỏ dấu, lọc theo danh sách phát / phong cách / cảm xúc / nhịp / độ dài / đã tải, đếm số bài, danh sách cuộn ảo). Lọc chạy ở
// máy chủ (GET /api/music/library) như bản web. Bấm bài mở chi tiết. `pickBook` + `pickScene`: chế độ chọn bài cho một đoạn ("Đổi bài" ›
// "Xem cả kho"): mỗi bài có "Dùng", chọn xong lưu như gợi ý sẵn có (PUT /api/books/<id>/music {pins}) rồi quay lại. Rời màn thì dừng nghe thử.
FocusScope {
    id: root
    objectName: "musicScreen"
    property string pickBook: ""
    property string pickScene: ""
    property int part: picking ? 1 : 0                  // 0 Đã lưu, 1 Kho nhạc
    property var filters: Logic.noFilters()
    property string query: ""
    property var meta: null
    property var list: null
    property var savedList: null
    property var downloads: null
    property string error: ""
    property bool loading: false
    property bool online: true
    readonly property bool picking: pickBook !== "" && pickScene !== ""
    readonly property real contentW: Math.min(width - 2 * Theme.margin, 880)
    readonly property real contentX: (width - contentW) / 2
    readonly property var shown: part === 1 ? (list ? list.tracks : []) : (savedList ? savedList.tracks : [])
    readonly property bool busy: !!(downloads && downloads.active && Object.keys(downloads.active).length)
    readonly property string previewing: Clip.current.indexOf("library:") === 0 ? Clip.current.slice(8) : ""

    property var requestGeneration: [0, 0]
    property bool alive: true
    function refresh() {
        loading = true
        const forSaved = part === 0
        const slot = part
        const generation = ++requestGeneration[slot]
        const effective = Object.assign({}, filters, {q: query})
        Api.quiet("GET", "/api/music/library" + Logic.libraryQuery(forSaved ? Logic.noFilters() : effective, forSaved), null, function(data, problem) {
            if (!root.alive || root.requestGeneration[slot] !== generation) return
            if (slot === root.part) {
                loading = false
                online = !problem
                error = problem || data.error || ""
            }
            if (problem) return
            if (forSaved) savedList = data; else list = data
        })
    }
    function loadMeta() { Api.quiet("GET", "/api/music/library/meta", null, function(data, problem) { if (!problem) meta = data }) }
    function pollDownloads() { Api.quiet("GET", "/api/music/library/downloads", null, function(data, problem) { if (!problem) { const was = busy; downloads = data; if (was && !busy) refresh() } }) }
    function setFilter(key, value) { const next = Object.assign({}, filters); next[key] = value; filters = next; refresh() }
    function clearFilters() { filters = Logic.noFilters(); refresh() }
    function save(links) {
        Api.quiet("POST", "/api/music/library/save", {links: links}, function(data, problem) {
            if (problem) { Api.notice = problem; return }
            downloads = data; refresh(); detail.reload()
        })
    }
    function unsave(links) {
        Api.quiet("POST", "/api/music/library/unsave", {links: links}, function(data, problem) {
            if (problem) { Api.notice = problem; return }
            downloads = data; refresh(); detail.reload()
        })
    }
    function cancelDownload(links) {
        Api.quiet("POST", "/api/music/library/cancel", {links: links}, function(data, problem) {
            if (problem) { Api.notice = problem; return }
            downloads = data; refresh(); detail.reload()
        })
    }
    function togglePreview(track) {
        if (!online && !track.downloaded) return
        const start = Number(track.audibleStart) || 0
        Clip.toggle("library:" + track.link, Logic.previewPath(track.link), start, undefined, Logic.previewVolume(track.lufs))
    }
    function use(link) {
        Api.quiet("PUT", "/api/books/" + encodeURIComponent(pickBook) + "/music", {pins: (function() { const pins = {}; pins[pickScene] = link; return pins })()}, function(data, problem) {
            if (problem) { Api.notice = problem; return }
            detail.open = false
            Api.notice = S.s_da_chon_bai_cho_doan_nay_774deab2
            Nav.back()
        })
    }
    function ban(link) {
        Api.quiet("PUT", "/api/books/" + encodeURIComponent(pickBook) + "/music", {ban: [link]}, function(data, problem) {
            if (problem) { Api.notice = problem; return }
            detail.open = false
            Api.notice = S.s_khong_tu_chon_02ae1742
        })
    }
    function search(text) { part = 1; query = text; refresh() }
    // Mở chi tiết một bài: dòng bài và thanh "Đang nghe thử" cùng gọi hàm này.
    function openTrack(link) { detail.show(link, picking ? {book: pickBook, scene: pickScene} : null) }

    onPartChanged: {
        if (part === 0) savedUsed = true; else libraryUsed = true
        presentPart()
        refresh()
    }
    onQueryChanged: queryTimer.restart()
    Component.onCompleted: { savedUsed = part === 0; libraryUsed = part === 1; loadMeta(); refresh(); pollDownloads() }
    Component.onDestruction: { alive = false; if (previewing !== "") Clip.stop() }
    onVisibleChanged: if (!visible && previewing !== "") Clip.stop()
    Timer { id: queryTimer; interval: 120; onTriggered: root.refresh() }
    Timer { interval: 700; repeat: true; running: root.busy && root.visible; onTriggered: root.pollDownloads() }

    ScreenHeader {
        id: header
        x: root.contentX; width: root.contentW
        title: root.picking ? S.s_chon_bai_cho_doan_840afc40 : S.s_nhac_0e4413e9
        showBack: root.picking
    }
    PageSwitch {
        id: tabs
        objectName: "musicParts"
        Reveal { target: tabs; shown: !root.picking }
        x: root.contentX; y: header.y + header.height + Theme.s16
        labels: [S.s_da_luu_6379aeba, S.s_kho_nhac_94affa81]
        index: root.part
        onPicked: index => root.part = index
    }
    readonly property real paneTop: root.picking ? header.y + header.height + Theme.s16 : tabs.y + tabs.height + Theme.s12
    property bool savedUsed: part === 0
    property bool libraryUsed: part === 1
    property real tabProgress: part
    function presentPart() {
        const loader = part === 0 ? savedPane : libraryPane
        if (loader.status === Loader.Ready) tabProgress = part
    }
    Behavior on tabProgress {
        NumberAnimation { duration: Theme.reduceMotion ? Math.min(120, Theme.motionReduced) : Theme.motionMedium; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
    }
    Loader {
        id: savedPane
        objectName: "musicSavedPane"
        x: 0; y: root.paneTop; width: root.width; height: Math.max(0, root.height - y - (bar.visible ? bar.height + Theme.s16 : 0))
        active: root.savedUsed; asynchronous: true
        opacity: 1 - root.tabProgress; visible: opacity > 0; enabled: root.part === 0
        transform: Translate { x: Theme.reduceMotion ? 0 : -24 * root.tabProgress }
        onStatusChanged: if (status === Loader.Loading) Later.incubate(savedPane)
        onLoaded: root.presentPart()
        sourceComponent: MusicPane { screen: root; part: 0 }
    }
    Loader {
        id: libraryPane
        objectName: "musicLibraryPane"
        x: 0; y: root.paneTop; width: root.width; height: Math.max(0, root.height - y - (bar.visible ? bar.height + Theme.s16 : 0))
        active: root.libraryUsed; asynchronous: true
        opacity: root.tabProgress; visible: opacity > 0; enabled: root.part === 1
        transform: Translate { x: Theme.reduceMotion ? 0 : 24 * (1 - root.tabProgress) }
        onStatusChanged: if (status === Loader.Loading) Later.incubate(libraryPane)
        onLoaded: root.presentPart()
        sourceComponent: MusicPane { screen: root; part: 1 }
    }
    // Each tab keeps its own geometry and scroll state. Only a requested pane is
    // created, with at most two pane owners for the lifetime of this screen.
    component MusicPane: Item {
        id: pane
        required property var screen
        required property int part
        readonly property var tracks: part === 1 ? (screen.list ? screen.list.tracks : []) : (screen.savedList ? screen.savedList.tracks : [])
        readonly property alias view: rows
        function syncTracks() { Logic.reconcileTracks(keyed, tracks) }
        onTracksChanged: syncTracks()
        Component.onCompleted: syncTracks()
        ListModel { id: keyed; dynamicRoles: true }
        Column {
            id: controls
            x: pane.screen.contentX; y: 0
            width: pane.screen.contentW
            spacing: Theme.s12
            Text {
                id: savedSize
                readonly property bool hasSavedSize: pane.part === 0 && !!pane.screen.savedList && Logic.showsSavedSize(pane.screen.savedList.saved)
                Reveal { shown: savedSize.hasSavedSize }
                width: parent.width; wrapMode: Text.Wrap
                text: hasSavedSize ? S.s_da_tai_0_bai_1_3cac202f(pane.screen.savedList.saved.count, Size.formatSize(pane.screen.savedList.saved.bytes)) : ""
                color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
            }
            FormField {
                objectName: "musicSearch"
                Reveal { shown: pane.part === 1 }
                width: parent.width
                label: S.s_tim_trong_kho_nhac_b9972ac9; placeholderText: S.s_tim_ten_bai_nguoi_sang_tac_fdee04f4
                text: pane.screen.query
                onTextChanged: pane.screen.query = text
            }
            Flow {
                objectName: "musicFilters"
                Reveal { shown: pane.part === 1 }
                width: parent.width
                spacing: Theme.s8
                Accessible.name: S.s_loc_kho_nhac_6c590fb5
                Repeater {
                    model: [
                        {key: "playlist", label: S.s_danh_sach_phat_26862e10, options: pane.screen.meta && pane.screen.meta.playlists ? pane.screen.meta.playlists.map(item => ({value: item.id, label: item.name})) : []},
                        {key: "style", label: S.s_phong_cach_d80ae8d9, options: pane.screen.meta && pane.screen.meta.styles ? pane.screen.meta.styles.map(item => ({value: item.id, label: item.label})) : []},
                        {key: "emotion", label: S.s_cam_xuc_05c1aee0, options: pane.screen.meta && pane.screen.meta.emotions ? pane.screen.meta.emotions.map(item => ({value: item.id, label: item.label})) : []},
                        {key: "tempo", label: S.s_nhip_8a75919d, options: [{value: "slow", label: S.s_cham_6ddeaddc}, {value: "mid", label: S.s_vua_8af1c03b}, {value: "fast", label: S.s_nhanh_c2385879}]},
                        {key: "length", label: S.s_do_dai_5e055f59, options: [{value: "short", label: S.s_duoi_2_phut_c8f6f04e}, {value: "mid", label: S.s_2_5_phut_29244d26}, {value: "long", label: S.s_tren_5_phut_42aafebc}]},
                    ]
                    delegate: Select {
                        required property var modelData
                        objectName: "musicFilter_" + modelData.key
                        width: 180
                        label: modelData.label
                        placeholder: modelData.label
                        unsetShowsPlaceholder: true
                        options: [{value: "", label: S.s_tat_ca_49c73a31}].concat(modelData.options)
                        value: pane.screen.filters[modelData.key] || ""
                        onPicked: value => pane.screen.setFilter(modelData.key, value)
                    }
                }
                ChoiceChip {
                    normalFill: Theme.hover
                    objectName: "musicFilterDownloaded"
                    text: S.s_da_tai_b7362bbf
                    selected: pane.screen.filters.downloaded
                    onClicked: pane.screen.setFilter("downloaded", !pane.screen.filters.downloaded)
                }
            }
            Item {
                Reveal { shown: pane.part === 1 }
                width: parent.width
                height: Math.max(count.height, clear.height)
                Text {
                    id: count
                    objectName: "musicCount"
                    anchors.verticalCenter: parent.verticalCenter
                    text: S.s_0_bai_1e392237(pane.screen.list ? pane.screen.list.count : 0)
                    color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
                }
                Row {
                    anchors.right: parent.right
                    spacing: Theme.s8
                    TextLink { id: clear; Reveal { shown: Logic.filtering(pane.screen.filters) } text: S.s_bo_loc_74de0064; onClicked: pane.screen.clearFilters() }
                    Button {
                        Reveal { shown: pane.screen.filters.playlist !== "" && !!pane.screen.list && pane.screen.list.missingBytes > 0 }
                        objectName: "musicSavePlaylist"
                        text: S.s_tai_ca_danh_sach_0_63e52378(Size.formatSize(pane.screen.list ? pane.screen.list.missingBytes : 0))
                        kind: "ghost"; size: "sm"; icon: "download"
                        onActivated: pane.screen.save(pane.screen.list.tracks.filter(track => !track.downloaded).map(track => track.link))
                    }
                }
            }
            Text {
                Reveal { shown: !pane.screen.online || pane.screen.error !== "" }
                width: parent.width; wrapMode: Text.Wrap
                text: pane.screen.error !== "" ? pane.screen.error : S.s_mat_mang_chi_nghe_thu_duoc_bai_da_tai_cab0d6f8
                color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
            }
        }
        ListView {
            id: rows
            property int panePart: pane.part
            objectName: "musicList"
            x: pane.screen.contentX; y: controls.y + controls.height + Theme.s8
            width: pane.screen.contentW
            height: Math.max(0, pane.height - y)
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            reuseItems: true
            model: keyed
            cacheBuffer: 600
            remove: Transition {
                NumberAnimation { property: "opacity"; to: 0; duration: Theme.reduceMotion ? Math.min(120, Theme.motionReduced) : Theme.motionFastOut }
            }
            displaced: Transition {
                NumberAnimation { properties: "x,y"; duration: Theme.reduceMotion ? 0 : Theme.motionFast; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeDecelerate }
            }
            add: Transition {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.reduceMotion ? Math.min(120, Theme.motionReduced) : Theme.motionFast }
            }
            delegate: MusicTrackRow {
                required property var payload
                required property int index
                property bool retiring: false
                property var retainedTrack: payload || ({})
                onPayloadChanged: if (!retiring && payload) retainedTrack = payload
                ListView.onRemove: retiring = true
                ListView.onReused: { retiring = false; retainedTrack = payload; opacity = 1 }
                readonly property var modelData: retainedTrack
                width: rows.width
                track: retainedTrack
                first: index === 0
                downloads: pane.screen.downloads
                styles: pane.screen.meta ? pane.screen.meta.styles : []
                online: pane.screen.online
                previewing: pane.screen.previewing === modelData.link
                previewLoading: Clip.loading
                picking: pane.screen.picking
                onPreview: pane.screen.togglePreview(modelData)
                onUse: pane.screen.use(modelData.link)
                onSave: pane.screen.save([modelData.link])
                onCancelDownload: pane.screen.cancelDownload([modelData.link])
                onClicked: pane.screen.openTrack(modelData.link)
            }
            footer: Column {
                id: rowFooter
                // ListView places its footer immediately when rows change. Keep
                // its painted position on the same clock as displaced rows.
                property real paintedY: y
                transform: Translate { y: rowFooter.paintedY - rowFooter.y }
                Behavior on paintedY {
                    enabled: !Theme.reduceMotion
                    NumberAnimation { duration: Theme.motionFast; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeDecelerate }
                }
                width: rows.width
                topPadding: Theme.s16
                spacing: Theme.s8
                Text {
                    Reveal { shown: !pane.screen.loading && pane.tracks.length === 0 }
                    text: pane.part === 0 ? S.s_chua_luu_bai_nao_6e7558df : S.s_khong_co_bai_nao_hop_5b5b11b5
                    color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
                }
                // "Nhạc của tôi" (nhạc tự nhập) là một phần của "Đã lưu" - một chỗ duy nhất, như MyMusicSection trong MusicScreen.tsx của web
                Loader {
                    width: parent.width
                    active: pane.part === 0
                    sourceComponent: MyMusicSettings { width: rows.width }
                }
            }
        }
        // DESIGN 5.5 "Mọi vùng cuộn dọc": mép mờ ở phía còn cuộn được, hàng không cụt cứng ở mép danh sách.
        ScrollEdges { target: rows; x: rows.x; y: rows.y; width: rows.width; height: rows.height }
        Scrollbar { target: rows }
        SmoothWheel { flick: rows }
    }
    // "Đang nghe thử · tên · ■": bấm thân thanh mở chi tiết bài đang nghe thử (cùng openTrack của dòng bài), ■ chỉ dừng; cả khung tới đáy màn nuốt cú bấm
    MusicPreviewBar {
        id: bar
        objectName: "musicPreviewBar"
        Reveal { shown: root.previewing !== "" }
        x: root.contentX; width: root.contentW
        y: root.height - height
        height: implicitHeight
        track: (root.list ? root.list.tracks : []).concat(root.savedList ? root.savedList.tracks : []).find(item => item.link === root.previewing) || null
        loading: Clip.loading
        paused: Clip.paused
        onOpened: root.openTrack(root.previewing)
        onStopped: Clip.stop()
    }
    MusicTrackDetail {
        id: detail
        meta: root.meta
        downloads: root.downloads
        picking: root.picking
        online: root.online
        previewing: root.previewing !== "" && root.previewing === detail.link
        previewLoading: Clip.loading
        onPreview: if (detail.detail) root.togglePreview(detail.detail)
        onSave: root.save([detail.link])
        onUnsave: root.unsave([detail.link])
        onCancelDownload: root.cancelDownload([detail.link])
        onUse: root.use(detail.link)
        onBan: root.ban(detail.link)
    }
}
