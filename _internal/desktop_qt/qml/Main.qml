import "UiStrings.js" as S
import QtQuick
import ABook
import "VoiceLogic.js" as VoiceLogic

// Cửa sổ chính: dải tiêu đề tự vẽ ở trên, thanh bên trái + ngăn xếp màn bên phải. Không còn khung hệ thống; WindowChrome (QWindowKit) giữ hành vi gốc
// của Windows (kéo, thu phóng, Aero Snap, Snap Layouts, bóng, bo góc).
// Back: Esc, Alt+Left, nút Back của chuột - đóng lớp nổi trên cùng trước, rồi lùi một màn; không bao giờ thoát app.
Window {
    id: win
    visible: false          // hiện sau khi WindowChrome gắn xong (Component.onCompleted)
    title: S.s_abook_1c37d334
    x: Bench.hiddenDesktop ? -10000 : 0
    y: Bench.hiddenDesktop ? -10000 : 0
    width: 1280
    height: 800
    property rect clientArea: chrome.clientWorkArea(win)
    minimumWidth: windowMode.mini || windowMode.transitioning ? 0 : Math.min(960, clientArea.width)
    minimumHeight: windowMode.mini || windowMode.transitioning ? 0 : Math.min(600, clientArea.height)
    color: startup.revealing ? (windowMode.mini ? Theme.panel : Theme.bg) : Theme.iconBackground

    StartupCover {
        id: startup
        anchors.fill: parent
        z: 10000
        // Keep every startup phase on the brand surface; failures must remain reachable.
        ready: win.uiVisible && startup.canReveal(Backend.state === Backend.Failed, Backend.libraryLoaded,
                                                Boolean(Backend.library.error), Api.loaded, Api.preferencesFailed)
    }

    WindowChrome { id: chrome }
    WindowMode {
        id: windowMode
        window: win
        workArea: win.clientArea
        fitGeometry: rect => chrome.fitRect(win, rect)
        miniHeight: miniPlayer.naturalHeight
        onExpanded: win.openNowPlaying()
        // Platform.exitApp = QCoreApplication::exit: Qt.quit() hỏi các cửa sổ trước, và cửa sổ đang ẩn khay / hộp đang mở có thể từ chối.
        onExitRequested: Platform.exitApp()
        onNotifyTray: if (win.tray) win.tray.showMessage(S.s_abook_1c37d334, S.s_abook_van_chay_o_khay_c4e8227a)
        onMiniChanged: chrome.setMini(mini)
    }
    readonly property bool uiVisible: visible && visibility !== Window.Minimized && visibility !== Window.Hidden
    Binding { target: Nav; property: "uiVisible"; value: win.uiVisible }
    readonly property var tray: trayLoader.item
    Loader {
        id: trayLoader
        active: !Bench.hiddenDesktop
        // `mode`, không `windowMode: windowMode`: trong component lồng, vế phải tìm thuộc tính của chính DesktopTray trước id của
        // Main, nên khay nhận null và mọi mục menu (Mở, Thoát...) không làm gì (0.4.174, chủ sách 24-11: bấm Thoát mà app vẫn ở khay).
        sourceComponent: DesktopTray { mode: windowMode }
    }
    MiniPlayer {
        id: miniPlayer
        width: 360; height: win.height
        visible: windowMode.miniOpacity > 0 && win.uiVisible
        opacity: windowMode.miniOpacity
        enabled: windowMode.mini && !windowMode.transitioning
        windowMode: windowMode
        framed: false
    }

    Binding { target: Theme; property: "reduceMotion"; value: Platform.reduceMotion }
    readonly property var nowPlaying: nowLoader.item          // Đang nghe (null cho tới lần mở đầu tiên)
    property int nowRequestGeneration: 0
    function cancelPendingNowPlaying() {
        ++nowRequestGeneration
        nowLoader.requestedOpen = false
        Nav.closedLayer(nowRequestLayer)
        if (nowLoader.status === Loader.Loading && !nowLoader.item) nowLoader.alive = false
    }
    function closeNowPlaying() {
        cancelPendingNowPlaying()
        if (nowPlaying) nowPlaying.close()
    }
    QtObject {
        id: nowRequestLayer
        Component.onCompleted: Keep.hold(nowRequestLayer)
        function close() { win.cancelPendingNowPlaying() }
        function dismiss() { win.cancelPendingNowPlaying() }
    }
    function openNowPlaying() {
        if (!Player.loaded) return
        nowLoader.requestGeneration = ++nowRequestGeneration
        nowLoader.requestedOpen = true
        nowLoader.alive = true
        dropTimer.stop()
        if (nowLoader.status === Loader.Ready) { nowLoader.requestedOpen = false; nowPlaying.show() }
        else if (Nav.layers.indexOf(nowRequestLayer) < 0) Nav.openLayer(nowRequestLayer)
    }
    // Lần mở khác của app (src/singleinstance.h): bấm lối tắt, bấm đúp file khi app đang mở - hiện cửa sổ rồi mở các file của nó.
    function otherLaunch(files) {
        windowMode.reveal()
        openFiles(files)
    }
    // Đường file trên dòng lệnh (bấm đúp .abook / .abookproj, "Mở bằng" một EPUB...): cùng lối với kéo thả vào "Thêm sách"
    // (AddBook.begin), nên .abook mở trang sách, .abookproj mở Studio, đuôi lạ hay file hỏng thành câu lỗi trong hộp. Host chưa
    // sẵn sàng (vừa khởi động) thì giữ lại tới lúc Ready.
    property var pendingFiles: []
    function openFiles(files) {
        if (!files || !files.length) return
        const list = []                                      // QStringList từ C++ là dãy của Qt, không phải mảng JS
        for (let i = 0; i < files.length; i++) list.push(String(files[i]))
        if (Backend.state !== Backend.Ready) { pendingFiles = pendingFiles.concat(list); return }
        addBook.begin(list)
    }
    function openBookId(id) {
        cancelPendingNowPlaying()
        Api.call("GET", "/api/listen/books/" + id, null, function(data, error) {
            if (!error) { stack.show(0, function() { stack.push(bookPage, {book: Object.assign({}, data, {bookId: data.id, coverKey: data.cover ? data.id + "/" + (data.cover.version || 0) : ""})}) }) }
        })
    }

    // Tên sách ở trình phát / thanh phát: thu Đang nghe rồi tới trang của cuốn đang nghe; đang đứng ở chính trang ấy thì không đẩy trùng (DESIGN.md L3c).
    function openPlayingBook() {
        closeNowPlaying()
        const top = stack.topPage(0)
        if (top && top.book && top.book.bookId === Player.bookId) {
            if (stack.current !== 0) stack.show(0)
            return
        }
        openBookId(Player.bookId)
    }

    Component { id: libraryScreen; LibraryScreen { fileOpening: addBook.opening; onOpenBook: (book, sourceItem) => stack.push(bookPage, { book: book }, sourceItem); onAddRequested: paths => addBook.begin(paths); onOpenFileRequested: addBook.openFile(); onStudioRequested: stack.show(1) } }
    Component { id: studioScreen; StudioScreen {} }
    Component { id: settingsScreen; SettingsScreen { onStudioRequested: stack.show(1) } }
    Component { id: musicScreen; MusicScreen {} }
    Listen {
        target: Nav
        // Từ Bài đang phát (trong Đang nghe): đóng Đang nghe trước để thấy màn Nhạc
        function onMusicRequested(query) { win.closeNowPlaying(); stack.show(3, function(page) { if (query !== "") page.search(query) }) }
        function onMusicPickRequested(book, scene) { win.closeNowPlaying(); stack.push(musicScreen, {pickBook: book, pickScene: scene}) }
    }
    Component { id: bookPage; BookPage { onNowPlayingRequested: win.openNowPlaying(); onEditRequested: data => editBook.begin(data); onSaveRequested: data => saveBookAs.quick(data); onSaveAsRequested: data => saveBookAs.begin(data); onRenameRequested: (data, chapter) => renameChapter.begin(data, chapter); onCastRequested: (kind, data) => castDialogs.begin(kind, data); onRecordRequested: (kind, data) => recordDialogs.begin(kind, data) } }

    Item {
        id: shell
        objectName: "mainShell"
        anchors.fill: parent
        visible: windowMode.fullOpacity > 0 && win.uiVisible
        opacity: windowMode.fullOpacity
        enabled: !windowMode.mini && !windowMode.transitioning
        focus: true

        // Người dùng bàn phím: Tab đầu tiên tới đây, bỏ qua thanh bên để vào thẳng nội dung (như web Shell). Chỉ trượt vào khi có tiêu điểm;
        // Đang nghe mở thì nội dung bên dưới bị khoá - nút ra khỏi Tab.
        Button {
            id: skipLink
            objectName: "skipToContent"
            z: 60
            x: 12
            y: activeFocus ? 12 : -height - 24
            opacity: activeFocus ? 1 : 0
            Reveal { shown: (!(win.nowPlaying && win.nowPlaying.open)) }
            enabled: !(win.nowPlaying && win.nowPlaying.open)
            text: S.s_toi_noi_dung_501e7d8d
            size: "sm"
            Behavior on y { NumberAnimation { duration: Theme.reduceMotion ? 0 : Theme.motionFast; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeDecelerate } }
            Behavior on opacity { NumberAnimation { duration: Theme.motionFast } }
            onActivated: {
                // Tiêu điểm tới ô đầu tiên của màn đang xem (thanh bên và thanh tiêu đề bị bỏ qua).
                let item = skipLink.nextItemInFocusChain(true)
                for (let guard = 0; item && item !== skipLink && guard < 1000; ++guard) {
                    for (let up = item; up; up = up.parent) if (up === stack) { item.forceActiveFocus(Qt.TabFocusReason); return }
                    item = item.nextItemInFocusChain(true)
                }
            }
        }

        Sidebar {
            id: sidebar
            z: 20          // mở tạm đè lên khung nội dung (kể cả Đang nghe)
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            compact: win.width < 1050
            currentSection: stack.current
            onSectionRequested: (index) => { win.cancelPendingNowPlaying(); stack.show(index) }
            onProjectRequested: id => { Nav.studioPeer = ""; stack.show(1, page => page.openProject(id)) }
            onPrecastRequested: id => stack.show(1, page => { page.openProject(id); page.openProjectTab("precast") })
            openProject: stack.current === 1 && stack.rootContent(1) && stack.rootContent(1).route === "project" && !Nav.studioPeer ? stack.rootContent(1).studioStore.bookId : ""
        }
        // Khung nội dung: màn hiện tại, thanh phát ở đáy, Đang nghe phủ lên trên cả hai
        Item {
            id: content
            anchors.left: sidebar.right
            anchors.right: parent.right
            anchors.top: titleBar.bottom
            anchors.bottom: parent.bottom

            ScreenStack {
                id: stack
                objectName: "screenStack"
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: playerBar.top
                roots: [libraryScreen, studioScreen, settingsScreen, musicScreen]
                onGenerationChanged: win.cancelPendingNowPlaying()
            }
            PendingIndicator {
                id: navigationPending
                objectName: "navigationPendingIndicator"
                delayMs: 0
                z: 10
                anchors.centerIn: stack
                pending: stack.loading
                TapShield { }
                Reveal { shown: navigationPending.pending }
            }
            PlayerBar {
                id: playerBar
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                thumbShown: !nowPlaying || nowPlaying.p <= 0
                contentOpacity: nowPlaying ? 1 - Math.min(1, nowPlaying.g * 3) : 1
                contentShift: nowPlaying ? -nowPlaying.g * 12 : 0
                onOpenRequested: win.openNowPlaying()
                onBookRequested: win.openPlayingBook()
                onSettingsRequested: group => { stack.show(2, page => { page.active = group }) }
            }
            // Đang nghe chỉ được dựng ở lần mở đầu tiên (thanh phát có sách nhưng chưa ai mở: không trả RAM / khung đầu của cả màn này).
            // Đã dựng thì giữ ít lâu sau khi đóng (mở lại liền không giật), rồi bỏ; cửa sổ thu nhỏ hay sách đóng thì bỏ ngay (RAM khi nghe nền).
            Loader {
                id: nowLoader
                objectName: "nowPlayingLoader"
                anchors.fill: parent
                property bool alive: false
                property bool requestedOpen: false
                property int requestGeneration: 0
                asynchronous: true
                active: alive
                onActiveChanged: if (active) Later.incubate(nowLoader)
                onLoaded: {
                    const accepted = requestedOpen && requestGeneration === win.nowRequestGeneration && Player.loaded
                    win.cancelPendingNowPlaying()
                    if (accepted) item.show()
                    else dropTimer.restart()
                }
                onStatusChanged: {
                    if (status === Loader.Loading) Later.incubate(nowLoader)
                    else if (status === Loader.Error) win.cancelPendingNowPlaying()
                }
                sourceComponent: NowPlaying {
                    bar: playerBar
                    onBookRequested: win.openPlayingBook()
                    onSettingsRequested: group => { close(); stack.show(2, page => { page.active = group }) }
                }
                Timer {
                    id: dropTimer
                    interval: 8000
                    onTriggered: if (nowLoader.item && nowLoader.item.p <= 0) nowLoader.alive = false
                }
                Listen {
                    target: nowLoader.item
                    function onPChanged() {
                        if (nowLoader.item.p > 0) dropTimer.stop()
                        else if (!Player.loaded) nowLoader.alive = false
                        else dropTimer.restart()
                    }
                }
                Listen {
                    target: win
                    function onVisibilityChanged() { if (win.visibility === Window.Minimized && nowLoader.item && nowLoader.item.p <= 0) nowLoader.alive = false }
                }
            }
            PendingIndicator {
                id: nowPlayingPending
                objectName: "nowPlayingPendingIndicator"
                delayMs: 0
                anchors.centerIn: parent
                pending: nowLoader.requestedOpen && nowLoader.status === Loader.Loading
                TapShield { }
                Reveal { shown: nowPlayingPending.pending }
            }
            PlayerNotice {
                id: notice
                z: 60
                anchors.horizontalCenter: parent.horizontalCenter
                y: nowPlaying && nowPlaying.open ? 64 : playerBar.y - height - Theme.s16
            }
        }

        TitleBar {
            id: titleBar
            z: 50          // trên cả thanh bên mở tạm; trong suốt, chỉ ba nút cửa sổ có hình
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            window: win
            chrome: chrome
        }

        // ---- phím tắt ----
        Shortcut { sequences: [StandardKey.Back]; onActivated: Nav.back() }          // Alt+Left
        Shortcut { sequences: ["Ctrl+1"]; onActivated: stack.show(0) }
        Shortcut { sequences: ["Ctrl+2"]; onActivated: stack.show(1) }
        Shortcut { sequences: ["Ctrl+3"]; onActivated: stack.show(2) }
        Shortcut { sequences: ["Ctrl+4"]; onActivated: stack.show(3) }
        Shortcut { sequences: ["Ctrl+Left"]; enabled: Player.loaded; onActivated: Player.previous() }
        Shortcut { sequences: ["Ctrl+Right"]; enabled: Player.loaded; onActivated: Player.next() }
        // Trình phát + "?" khi không có ô nào đang nhận phím đó (danh sách Thư viện giữ mũi tên của nó, ô nhập giữ chữ của nó)
        Keys.onPressed: (event) => { if (keys.handle(event)) event.accepted = true }
        // Nút Back (nút bên) của chuột
        TapHandler {
            acceptedButtons: Qt.BackButton
            gesturePolicy: TapHandler.ReleaseWithinBounds
            onTapped: Nav.back()
        }
    }
    Shortcut { sequences: ["Ctrl+Shift+M"]; enabled: Player.loaded; onActivated: windowMode.mini ? windowMode.expand() : windowMode.enter() }
    Shortcut { sequences: ["Escape"]; onActivated: windowMode.mini ? windowMode.expand() : Nav.back() }
    Shortcut { sequences: ["Space"]; enabled: windowMode.mini && Player.loaded; onActivated: Player.toggle() }
    Shortcut { sequences: ["Left"]; enabled: windowMode.mini && Player.loaded; onActivated: Player.skip(-Player.skipSeconds) }
    Shortcut { sequences: ["Right"]; enabled: windowMode.mini && Player.loaded; onActivated: Player.skip(Player.skipSeconds) }
    // Bar bị ẩn / ô giữ tiêu điểm biến mất thì phím về lại shell
    onActiveFocusItemChanged: if (!activeFocusItem) shell.forceActiveFocus()

    // ---- lớp phủ: bảng nổi và chú thích, vẽ trên cùng, không bị khung cuộn cắt ----
    ConnectionPopover {
        id: popover
        anchorItem: sidebar.chip
    }
    Listen { target: Nav; function onBookRequested(id) { win.openBookId(id) } }
    Dfix0Deferred {
        id: addBook
        objectName: "addBookLoader"
        active: false
        readonly property bool opening: item ? item.opening : false
        sourceComponent: AddBook { onOpenBook: id => win.openBookId(id); onOpenStudio: id => stack.show(1) }
        function begin(paths) { invoke(owner => owner.begin(paths)) }
        function openFile() { invoke(owner => owner.openFile()) }
    }
    // Construct book actions on first use, then retain their state and pending
    // requests for the window's lifetime. Invocation waits for the async owner before begin().
    Dfix0Deferred {
        id: editBook
        objectName: "editBookLoader"
        active: false
        sourceComponent: EditBook {}
        function begin(data) { invoke(owner => owner.begin(data)) }
    }
    Dfix0Deferred {
        id: renameChapter
        objectName: "renameChapterLoader"
        active: false
        sourceComponent: EditBookRename {}
        function begin(data, chapter) { invoke(owner => owner.begin(data, chapter)) }
    }
    Dfix0Deferred {
        id: castDialogs
        objectName: "castDialogsLoader"
        anchors.fill: parent
        active: false
        sourceComponent: CastDialogs {}
        function begin(kind, data) { invoke(owner => owner.begin(kind, data)) }
    }
    Dfix0Deferred {
        id: recordDialogs
        objectName: "recordDialogsLoader"
        active: false
        sourceComponent: RecordDialogs { onOpenBook: id => win.openBookId(id) }
        function begin(kind, data) { invoke(owner => owner.begin(kind, data)) }
    }
    // Câu mẫu của một người bắt đầu phát thì sách đang nghe tạm dừng (hai tiếng không chồng lên nhau)
    Listen { target: Clip;
        function onStarted() { if (Player.playing) Player.pause() }
        function onCurrentChanged() { if (Clip.music) Player.pause() }
    }
    Listen { target: Player;
        // Lần hẹn giờ người nghe vừa tự đặt: nhớ qua các lần mở app (tuỳ chọn `lastSleep`), lần sau hộp hẹn giờ mở sẵn ở mốc này.
        // Lưu xong hết thì Player lại nhận mốc từ tuỳ chọn (trong lúc còn lưu, bản cũ về muộn không kéo mốc lùi).
        function onLastSleepChosen(value) { Api.rememberLastSleep(value, function() { Player.lastSleepSaved() }) }
        function onPlayingChanged() { if (Player.playing && Clip.music) Clip.stop() }
        function onBufferingChanged() { if (Player.buffering && Clip.music) Clip.stop() }
    }
    Dfix0Deferred {
        id: saveBookAs
        objectName: "saveBookAsLoader"
        active: false
        sourceComponent: EditBookSaveAs {}
        function begin(data) { invoke(owner => owner.begin(data)) }
        function quick(data) { invoke(owner => owner.quick(data)) }
    }
    // Cài đặt › Giao diện: "Phím tắt chữ" (M, [ ], ?), "Âm thanh chạm", "Nền đọc" - có hiệu lực ngay khi đổi (desktop/App.tsx)
    readonly property bool letterShortcuts: Api.preferences.letterShortcuts !== false
    PlayerKeys { id: keys; letters: win.letterShortcuts; onShortcutsRequested: shortcuts.show() }
    LazyPopup {
        id: shortcuts
        objectName: "shortcutsLoader"
        active: false
        sourceComponent: ShortcutsDialog { letters: win.letterShortcuts }
    }
    Binding { target: Feedback; property: "sounds"; value: Api.preferences.touchSounds !== false }
    Binding { target: Theme; property: "readingSurface"; value: ["paper", "ivory", "night"].indexOf(Api.preferences.readingSurface) >= 0 ? Api.preferences.readingSurface : "auto" }
    Listen {
        target: Backend
        function onStateChanged() {
            if (Backend.state !== Backend.Ready) return
            Api.bind(DesktopApi, Theme); Api.load()
            Api.watchImports()      // lượt thêm sách dở / đang chạy (app thoát giữa chừng): hiện ở thanh bên kèm Thử lại
            const files = win.pendingFiles
            win.pendingFiles = []
            win.openFiles(files)
        }
        function onLibraryFetched(books) {
            if (books.some(book => Api.needsVoiceList(book))) Api.ensureVoiceName()
        }
    }
    function configurePlayer() {
        const voice = VoiceLogic.resolveVoice(Api.voiceList, Api.defaultVoice)
        Player.configure(Object.assign({}, Api.preferences, {readAloudVoice: voice ? voice.id : ""}))
        let allowed = []
        try { allowed = JSON.parse(Api.store("abook-readaloud-online-ok") || "[]") } catch (error) {}
        Narration.configure(Api.voiceList, Array.isArray(allowed) ? allowed : [])
    }
    Dfix0Deferred {
        id: onlineVoice
        objectName: "onlineVoiceLoader"
        active: false
        sourceComponent: PlayerConsent {}
        function ask(voice, done) { invoke(owner => owner.ask(voice, done)) }
    }
    Listen {
        target: Player
        function onBookChanged() { win.cancelPendingNowPlaying() }
        function onLoadedChanged() { if (!Player.loaded) { win.cancelPendingNowPlaying(); onlineVoice.dismiss() } }
    }
    Listen {
        target: Narration
        function onConsentRequested(voice) {
            onlineVoice.ask(voice, function(picked) {
                if (!picked) { Narration.cancelConsent(); Player.pause(); return }
                win.configurePlayer()
                if (picked.id === voice.id) Narration.authorize(picked.provider)
                else Player.chooseVoice(picked.id, true)
            })
        }
    }
    Listen {
        target: Api
        function onPreferencesChanged() { win.configurePlayer() }
        function onVoiceListChanged() { win.configurePlayer() }
        function onDefaultVoiceChanged() { win.configurePlayer() }
    }
    // Sự kiện host chuyển lên vỏ (UpdateListener của desktop/App.tsx): vừa có bản mới thì đọc lại /api/app để hiện "Cập nhật ABook";
    // tải bản mới hỏng thì nói lời vỏ đã viết sẵn
    Listen {
        target: Backend
        function onHostEvent(name, detail) {
            if (name === "abook-update") Api.call("GET", "/api/app", null, function(data, error) { if (!error) Api.info = data })
            else if (name === "abook-update-failed") Api.notice = S.s_chua_tai_duoc_ban_moi_ce6632c0 + (detail ? "\n" + detail : "")
        }
    }
    // Lời báo của app: góc trên bên phải, cách dải tiêu đề và mép phải 16 px; dưới mặt hộp / bảng.
    ToastStack {
        visible: !windowMode.mini && win.uiVisible
        anchors.right: parent.right
        anchors.rightMargin: 16
        y: titleBar.height + 16
    }
    Listen {
        target: sidebar.chip
        function onClicked() { popover.open ? popover.close() : popover.show() }
    }

    Rectangle {
        id: tip
        z: 100
        readonly property rect a: Nav.tipAnchor
        visible: opacity > 0
        opacity: Nav.tipShown ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Nav.tipShown ? Theme.motionFast : Theme.motionFastOut } }
        height: tipLabel.implicitHeight + 12
        width: tipLabel.implicitWidth + 20
        radius: Theme.radiusControl
        color: Theme.text
        x: Math.max(8, Math.min(win.width - width - 8, a.x + a.width / 2 - width / 2))
        y: a.y + a.height + 8 + height > win.height ? a.y - height - 8 : a.y + a.height + 8
        Text {
            id: tipLabel
            anchors.centerIn: parent
            text: Nav.tipText
            color: Theme.bg
            font.pixelSize: Theme.sizeCaption
        }
    }

    // ---- cài đặt cửa sổ và chủ đề ----
    function restoreGeometry() {
        const saved = Platform.setting("window", "").split(",").map(Number)
        if (saved.length !== 5 || saved.some(isNaN)) return
        const rect = chrome.fitRect(win, Qt.rect(saved[0], saved[1], Math.max(minimumWidth, saved[2]), Math.max(minimumHeight, saved[3])))
        x = rect.x; y = rect.y; width = rect.width; height = rect.height
        if (saved[4] === 1) visibility = Window.Maximized
    }
    function refitWindow() {
        clientArea = chrome.clientWorkArea(win)
        if (windowMode.transitioning || windowMode.mini || visibility !== Window.Windowed) return
        const rect = chrome.fitRect(win, Qt.rect(x, y, width, height))
        x = rect.x; y = rect.y; width = rect.width; height = rect.height
    }
    Listen { target: chrome; function onWorkAreaChanged() { win.refitWindow() } }
    onVisibilityChanged: if (visibility === Window.Windowed) Later.call(win, win.refitWindow)
    onClosing: close => windowMode.closeRequested(close, tray && tray.available && !Bench.enabled)
    Listen {
        target: Qt.application
        function onStateChanged() { if (Qt.application.state === Qt.ApplicationActive) Platform.refresh() }
    }

    Component.onCompleted: {
        if (!chrome.attach(win, titleBar, titleBar.minimizeButton, titleBar.maximizeButton, titleBar.closeButton))
            console.warn(S.s_windowchrome_khong_gan_duoc_khung_cua_so_b990d2d6)
        clientArea = chrome.clientWorkArea(win)
        chrome.keepClickable(sidebar.toggleButton)       // nút thu / mở thanh bên nằm trong dải kéo được
        Theme.mode = Platform.setting("themeMode", "auto")
        Nav.stack = stack
        Nav.windowMode = windowMode
        if (!Bench.enabled) {
            restoreGeometry()
            const rect = chrome.fitRect(win, Qt.rect(x, y, width, height))
            x = rect.x; y = rect.y; width = rect.width; height = rect.height
        }
        stack.show(0)
        Bench.attach(win)
        Bench.note("tray_available:" + (tray ? tray.available : false))
        win.visible = true
    }

    BenchScenario { stack: stack; win: win; nowPlaying: win.nowPlaying }
}
