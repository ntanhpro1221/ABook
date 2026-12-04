import "UiStrings.js" as S
import QtQuick
import ABook
import "PeerStudio.js" as Peer

// Studio: danh sách dự án (ProjectsScreen), trang một dự án (ProjectScreen) và trình tạo dự án (NewProjectScreen), DESIGN.md mục 7. Ba màn con là MỘT lớp
// of Back (Esc / Alt+Left returns to the list), sharing ContentSlide; reselecting Studio also returns to the list.
// Studio của máy tính đã ghép (Nav.studioPeer, "Mở Studio" ở Máy tính khác; desktop/App.tsx + PeerBar.tsx): hỏi /api/app của máy ấy qua cầu nối
// (webui/peer_studio.py) - vào được thì thanh "Đang mở Studio của <máy>" + "Về máy này" và CÙNG các màn con ấy, mọi lời gọi đi qua
// /api/peers/<mã>/studio/... (StudioStore); máy ấy chỉ cho nghe thì nói bật quyền ở đâu (StudioClosed); chưa vào được thì nói vì sao (PeerTrouble),
// máy ấy im thì tự hỏi lại mỗi 5 giây và tự mở khi nó trả lời.
Item {
    id: root
    UiActivity { target: root; id: activity; onResumed: { root.ask(); dataStore.refreshNow() } }
    readonly property bool expanded: Theme.widthClass(width) >= 2
    property real wideT: expanded ? 1 : 0
    Behavior on wideT {
        NumberAnimation { duration: Theme.reduceMotion ? 0 : Theme.motionMedium; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
    }
    readonly property real bodyWidth: Math.min(width - 2 * Theme.margin, 800)
    readonly property string peer: Nav.studioPeer
    property var peerInfo: null         // /api/app của máy kia (có peer.name, listenOnly)
    property string trouble: ""         // lời máy chủ khi chưa vào được ("" = chưa có lỗi)
    property bool silent: false         // máy kia không trả lời (503 unreachable): hỏi lại tới khi nó về
    property int asked: 0
    property real watchedMs: 0
    // Màn đang hiện: "own" Studio của máy này, "loading" đang hỏi máy kia, "open" đã vào, "closed" chỉ được nghe, "trouble" chưa vào được
    readonly property string view: !peer ? "own" : peerInfo ? (peerInfo.listenOnly ? "closed" : "open") : trouble !== "" ? "trouble" : "loading"

    function ask() {
        const mine = ++asked
        const peer = root.peer
        if (!peer || !Api.transport) return
        Api.transport.request("GET", Peer.throughPeer("/api/app", peer), null, function(status, data) {
            if (mine !== root.asked || peer !== root.peer) return
            if (status >= 200 && status < 300) {
                root.peerInfo = data
                root.trouble = ""
                root.silent = false
                return
            }
            root.trouble = data && (data.message || data.error) || S.s_may_kia_khong_tra_loi_aabbe89f
            root.silent = Boolean(data && data.unreachable)
        })
    }
    function home() { Nav.studioPeer = "" }
    onPeerChanged: {
        peerInfo = null; trouble = ""; silent = false; watchedMs = 0
        ++newGeneration; pendingNew = null
        newLoader.active = false
        goList()
        if (peer) ask(); else asked++
    }
    Component.onCompleted: {
        shownKey = screenKey; navigationReady = true
        // Publish the lightweight shell before compiling route descendants.
        Later.call(root, function() { root.contentRequested = true })
        if (peer) ask()
    }
    property bool contentRequested: false
    // Máy kia im: hỏi lại mỗi 5 giây, thôi sau 30 phút (watchUntilBack)
    Timer {
        interval: Peer.WATCH_EVERY_MS
        repeat: true
        running: activity.running && root.view === "trouble" && root.silent && root.watchedMs < Peer.WATCH_GIVE_UP_MS
        onTriggered: { root.watchedMs += interval; root.ask() }
    }

    Loader {
        id: bar
        width: root.width
        property bool retainDuringExit: false
        active: root.peer !== "" || retainDuringExit
        function releaseIfClosed() {
            if (root.peer === "" && (!item || item.reveal === 0)) retainDuringExit = false
        }
        onLoaded: { retainDuringExit = true; releaseIfClosed() }
        Listen { target: root; function onPeerChanged() { bar.releaseIfClosed() } }
        Listen { target: bar.item; function onRevealChanged() { bar.releaseIfClosed() } }
        sourceComponent: PeerBar {
            objectName: "peerBar"
            width: root.width
            open: root.view === "open"
            name: root.peerInfo && root.peerInfo.peer ? root.peerInfo.peer.name : ""
            listenOnly: Boolean(root.peerInfo && root.peerInfo.listenOnly)
            contentX: (root.width - root.bodyWidth) / 2
            contentWidth: root.bodyWidth
            onHome: root.home()
        }
    }
    // ---- dữ liệu và đường đi ----
    StudioStore {
        id: dataStore
        peer: root.peer
        peerInfo: root.peerInfo
        active: activity.running
        libraryWanted: (root.view === "own" || root.view === "open") && root.route === "list"
    }
    readonly property var studioStore: dataStore
    readonly property var projectsScreenModel: projectsLoader.item ? projectsLoader.item.rowKeys : null
    readonly property string projectsKind: projectsLoader.item ? projectsLoader.item.kind : ""
    readonly property var projectsList: projectsLoader.item ? projectsLoader.item.list : null
    readonly property string shownTab: projectLoader.item ? projectLoader.item.shownTab : ""
    readonly property var projectScreenList: projectLoader.item ? projectLoader.item.list : null
    property string route: "list"           // "list" | "project" | "new"
    property string newMode: ""             // "" | "redo" | "continue"
    property bool layerOpen: false
    property bool newAfterPeer: false       // "Tạo trên <máy>": vào Studio của máy ấy rồi mở thẳng trình tạo
    property bool pickNow: false            // tới từ nút "Dự án mới": mở luôn hộp chọn file
    readonly property var newStore: newLoader.item
    function goList() { ++newGeneration; pendingNew = null; pendingTab = ""; route = "list"; newMode = ""; pickNow = false }
    function openProject(id) { ++newGeneration; pendingNew = null; dataStore.openBook(id); route = "project"; pickNow = false }
    // Mở dự án vừa mở ở một tab (lời mời "Duyệt" -> tab=precast của web): trang đã dựng thì chọn ngay, chưa thì chọn khi Loader dựng xong
    property string pendingTab: ""
    function openProjectTab(tab) {
        if (projectLoader.item) projectLoader.item.pickTab(tab)
        else pendingTab = tab
    }
    // Trình tạo dựng muộn (lần đầu mở) và sống tiếp để nháp không mất khi rời trang; "Sửa thiết lập" / "Làm tiếp" điền sẵn từ máy chủ một lần
    property int newGeneration: 0
    property var pendingNew: null
    function applyNewIntent() {
        const request = pendingNew
        if (!newStore || !request || request.generation !== newGeneration || request.peer !== peer || route !== "new") return
        pendingNew = null
        if (request.mode === "redo") newStore.loadRedo(request.id)
        else if (request.mode === "continue") newStore.loadContinuation(request.id)
    }
    function openNew(mode, id) {
        newMode = mode || ""
        pickNow = !newMode
        route = "new"
        pendingNew = {generation: ++newGeneration, peer: peer, mode: newMode, id: id}
        newLoader.active = true
        applyNewIntent()
    }
    onViewChanged: if (view === "open" && newAfterPeer) { newAfterPeer = false; openNew("", "") }
    onRouteChanged: {
        if (route === "list") { dataStore.openBook(""); if (layerOpen) { Nav.closedLayer(routeLayer); layerOpen = false } }
        else if (!layerOpen) { Nav.openLayer(routeLayer); layerOpen = true }
    }
    QtObject { id: routeLayer; readonly property bool route: true; function close() { root.goList() } }
    Component.onDestruction: if (layerOpen) Nav.closedLayer(routeLayer)
    Listen { target: Nav.stack; function onReselected(index) { if (index === 1) root.goList() } }

    // Capture the old page and slide both pages on one clock. Initial creation has no outgoing page.
    readonly property string screenKey: (view === "own" || view === "open") ? "route:" + route : view
    property string shownKey: "route:list"
    property bool navigationReady: false
    readonly property real phase: swap.phase
    onScreenKeyChanged: {
        if (!navigationReady) return
        const target = screenKey
        const back = screenKey === "route:list" && shownKey !== "route:list"
        swap.change(function() { root.shownKey = target }, back)
    }
    ContentSlide {
        id: swap; objectName: "studioContentSlide"; x: 0; y: (bar.item ? bar.item.height : 0); width: root.width; height: root.height - y
        sourceItem: content.visible ? content : body
    }
    readonly property string shownView: shownKey.indexOf("route:") === 0 ? (peer ? "open" : "own") : shownKey
    readonly property bool waitingForList: (shownView === "own" || shownView === "open")
        && shownKey === "route:list" && projectsLoader.status !== Loader.Ready

    // ---- danh sách / trang dự án / chỗ giữ cho trình tạo ----
    Item {
        id: content
        objectName: "studioContent"
        y: bar.item ? bar.item.height : 0
        width: parent.width
        height: parent.height - y
        Reveal { shown: root.shownView === "own" || root.shownView === "open" }
        opacity: Theme.reduceMotion ? root.phase : 1
        transform: Translate { x: swap.incomingShift }
        // Dữ liệu của trình tạo sách: dựng muộn, sống tiếp khi rời trang (nháp không mất)
        // Only the current route is incubated. The draft owner is retained;
        // project/new visual trees are released after ContentSlide captures exit.
        Loader {
            id: newLoader
            active: false
            asynchronous: true
            function beginLoad() {
                setSource(Qt.resolvedUrl("NewProjectStore.qml"), {store: dataStore,
                    active: Qt.binding(function() { return root.route === "new" })})
                Later.incubate(newLoader)
            }
            onActiveChanged: if (active) beginLoad()
            onStatusChanged: if (status === Loader.Loading) Later.incubate(newLoader)
            onLoaded: {
                root.applyNewIntent()
            }
        }
        Listen {
            target: newLoader.item
            function onCreated(id) { root.openProject(id) }
            function onLeaveRequested(id) { if (id) root.openProject(id); else root.goList() }
        }
        Loader {
            id: projectsLoader
            objectName: "studioProjectsLoader"
            anchors.fill: parent
            active: root.contentRequested && (root.view === "own" || root.view === "open")
            asynchronous: true
            function beginLoad() {
                setSource(Qt.resolvedUrl("ProjectsScreen.qml"), {store: dataStore, objectName: "projectsScreen"})
                Later.incubate(projectsLoader)
            }
            Reveal { target: projectsLoader; shown: root.shownKey === "route:list" }
            enabled: root.shownKey === "route:list"
            Component.onCompleted: if (active) beginLoad()
            onActiveChanged: if (active) beginLoad()
            onStatusChanged: if (status === Loader.Loading) Later.incubate(projectsLoader)
        }
        Listen {
            target: projectsLoader.item
            function onProjectOpened(id) { root.openProject(id) }
            function onNewRequested() { root.openNew("", "") }
            function onNewProjectRequested(mode, id) { root.openNew(mode, id) }
            function onListenRequested(id) { root.listen(id) }
        }
        Loader {
            id: projectLoader
            objectName: "studioProjectLoader"
            anchors.fill: parent
            active: root.shownKey === "route:project"
            asynchronous: true
            function beginLoad() {
                setSource(Qt.resolvedUrl("ProjectScreen.qml"), {store: dataStore, objectName: "projectScreen", contentReady: false})
                Later.incubate(projectLoader)
            }
            onActiveChanged: if (active) beginLoad()
            onStatusChanged: if (status === Loader.Loading) Later.incubate(projectLoader)
            onLoaded: {
                // Nested row delegates must not extend this owner's incubation.
                item.contentReady = true
                if (root.pendingTab !== "") { item.pickTab(root.pendingTab); root.pendingTab = "" }
            }
        }
        Listen {
            target: projectLoader.item
            function onBackRequested() { root.goList() }
            function onListenRequested(id) { root.listen(id) }
            function onNewProjectRequested(mode, id) { root.openNew(mode, id) }
        }
        Loader {
            id: newScreenLoader
            objectName: "studioNewLoader"
            anchors.fill: parent
            active: !!newLoader.item && root.shownKey === "route:new"
            asynchronous: true
            function beginLoad() {
                setSource(Qt.resolvedUrl("NewProjectScreen.qml"), {objectName: "newProjectScreen",
                    form: Qt.binding(function() { return root.newStore }),
                    pickOnOpen: Qt.binding(function() { return root.pickNow })})
                Later.incubate(newScreenLoader)
            }
            onActiveChanged: if (active) beginLoad()
            onStatusChanged: if (status === Loader.Loading) Later.incubate(newScreenLoader)
        }
        Listen {
            target: newScreenLoader.item
            function onSetupRequested() { root.goList() }
            function onProjectRequested(id) { root.openProject(id) }
            function onPeerRequested(id) { root.newAfterPeer = true; Nav.openPeerStudio(id) }
        }
        PendingIndicator {
            objectName: "studioLoading"
            anchors.centerIn: parent
            pending: (root.shownKey === "route:list" && projectsLoader.status === Loader.Loading)
                || (root.shownKey === "route:project" && projectLoader.status === Loader.Loading)
                || (root.shownKey === "route:new" && (!newLoader.item || newScreenLoader.status === Loader.Loading))
        }
    }
    function listen(id) {
        if (root.peer) { Api.notice = S.s_sach_cua_may_ay_nghe_o_thu_vien_cua_may_ay_f35fec7d; return }
        Nav.bookRequested(id)
    }

    // ---- các trạng thái của Studio máy khác ----
    ScreenHeader {
        id: header
        objectName: "studioHeader"
        Reveal { target: header; shown: !content.visible || root.waitingForList }
        x: (parent.width - width) / 2
        y: bar.item ? bar.item.height : 0
        width: root.waitingForList ? Math.min(root.width - 2 * Theme.margin, 1180) : root.bodyWidth
        title: S.s_studio_0aa91af2
        subtitle: root.waitingForList ? S.s_dang_tai_danh_sach_du_an_269d378e : ""
    }
    Loader {
        id: body
        active: root.shownView !== "own" && root.shownView !== "open"
        objectName: "studioBody"
        x: (parent.width - root.bodyWidth) / 2
        y: header.y + header.height
        width: root.bodyWidth
        height: parent.height - y
        Reveal { shown: !content.visible }
        opacity: Theme.reduceMotion ? root.phase : 1
        transform: Translate { x: swap.incomingShift }
        // Thiết bị này chỉ được nghe ở máy kia (StudioClosed): nói bật quyền ở đâu
        sourceComponent: Item {
                width: body.width; height: body.height
            EmptyState {
                id: studioClosed
                objectName: "studioClosed"
                Reveal { target: studioClosed; shown: root.shownView === "closed" }
                y: 0           // màn trạng thái: khối đứng giữa thân màn (web `fill`)
                fillHeight: parent.height
                width: parent.width
                icon: "clapperboard"
                title: Peer.listenOnlyLine(Peer.listenOnlyOwner(root.peerInfo))
                text: S.s_sach_cua_may_ay_van_nghe_duoc_o_thu_vien_04fff8ae
                Button { objectName: "studioClosedLibrary"; text: S.s_ve_thu_vien_992fad7b; onActivated: { root.home(); if (Nav.stack) Nav.stack.show(0) } }
            }
            // Chưa vào được Studio của máy kia (PeerTrouble): lời máy chủ; máy ấy im thì tự mở lại khi nó trả lời
            EmptyState {
                id: peerTrouble
                objectName: "peerTrouble"
                Reveal { target: peerTrouble; shown: root.shownView === "trouble" }
                y: 0           // màn trạng thái: khối đứng giữa thân màn (web `fill`)
                fillHeight: parent.height
                width: parent.width
                icon: "laptop"
                title: root.trouble
                text: root.silent ? S.s_studio_tu_mo_khi_may_ay_tra_loi_lai_f4f4f246 : ""
                Button { objectName: "peerTroubleHome"; text: S.s_ve_may_nay_d9404884; onActivated: root.home() }
            }
        }
    }
}
