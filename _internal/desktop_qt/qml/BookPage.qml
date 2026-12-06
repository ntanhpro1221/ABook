import "UiStrings.js" as S
import QtQuick
import ABook
import "EditBookLogic.js" as Logic
import "CastLogic.js" as Cast
import "RecordLogic.js" as Records
import "BookLogic.js" as BookText
import "TextWrap.js" as TextWrap

// One width rule on the content area. Geometry interpolates without reparenting,
// so the cover, chapter scroll position and delegates survive a class change.
Item {
    id: root
    signal editRequested(var data)
    signal saveRequested(var data)
    signal saveAsRequested(var data)
    signal renameRequested(var data, var chapter)       // "Đổi tên chương…" ở menu "…" của dòng chương: hộp EditBookRename của Main.qml
    signal castRequested(string kind, var data)         // hộp của tab Nhân vật (CastDialogs của Main.qml): "merge" | "rename" | "gender" | "voice" | "narrator"
    signal recordRequested(string kind, var data)       // hộp / việc của hồ sơ nghe (RecordDialogs của Main.qml): "create" | "rename" | "move" | "delete" | "activate"
    property var book: ({})
    property real transitionProgress: 1
    function transitionReveal(delay) { return Math.max(0, Math.min(1, (transitionProgress - delay) / (Theme.bookRevealEnd - delay))) }
    readonly property bool expanded: width >= Theme.widthExpanded || (height < 480 && width >= Theme.widthMedium)
    property real split: expanded ? 1 : 0
    // First make room horizontally, then lift the chapter list beside the summary.
    // The reverse follows the same route, keeping text clear of the moving cover.
    readonly property real summaryT: Math.min(1, split * 2)
    readonly property real chapterT: Math.max(0, split * 2 - 1)
    Behavior on split {
        NumberAnimation {
            duration: Theme.reduceMotion ? 0 : Theme.motionMedium
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.easeStandard
        }
    }
    readonly property real leftWidth: Math.min(width < Theme.widthExpanded ? Math.max(0, width - 2 * Theme.margin) * 0.42 : 380, 320 + Math.max(0, width - Theme.widthExpanded) * 0.06)
    readonly property real compositionWidth: Math.max(0, Math.min(width - 2 * Theme.margin, 1360, leftWidth + Theme.s32 + Theme.listMeasure))
    // Short stacked windows also reserve space for the current-chapter action and chapter rows.
    readonly property real compactCoverH: Math.min(150, height * 0.20)
    readonly property real wideCoverH: Math.max(0, Math.min(height * 0.4, stage.height - info.height - Theme.s16))
    readonly property real stackedHeight: Math.max(compactCoverH, info.height) + Theme.s24

    BookDetail {
        id: bookDetail          // không đặt tên `detail`: trong hàng chương, `detail` là thuộc tính chữ của ChapterRow
        bookId: root.book.bookId || ""
    }
    ScreenHeader {
        id: header
        objectName: "bookHeader"
        // Nút ← thẳng mép khối nội dung, kể cả khi khối bị giới hạn 1360 và căn giữa ở khổ rất lớn.
        x: stage.x
        width: stage.width
        showBack: true
        backLabel: S.s_ve_thu_vien_992fad7b
        title: ""
        implicitHeight: Theme.s32 + Theme.headerRow
    }
    // Cuốn đầy đủ (quyền sửa, số thay đổi...): nạp lúc mở trang và sau mỗi lần sửa
    property var fullBook: ({})
    readonly property bool volumePicker: (fullBook.volumes || []).length > 1 && bookDetail.selectedVolume < 0
    onFullBookChanged: if (Api.needsVoiceList(fullBook)) Api.ensureVoiceName()
    function loadFull() {
        const id = root.book.bookId
        if (!id) return
        Api.call("GET", "/api/listen/books/" + id, null, function(data, error) { if (!error && id === root.book.bookId) root.fullBook = data })
    }
    onBookChanged: if (root.book.bookId && root.book.bookId !== fullBook.id) loadFull()
    Listen {
        target: Api
        function onEdited(bookId) {
            if (bookId !== root.book.bookId) return
            bookDetail.reload()         // dấu "đã nghe" của từng chương theo hồ sơ nghe vừa đổi
            Api.call("GET", "/api/listen/books/" + bookId, null, function(data, error) {
                if (!error) {
                    root.fullBook = data
                    root.book = Object.assign({}, root.book, data, {bookId: data.id, coverKey: data.cover ? data.id + "/" + (data.cover.version || 0) : ""})
                }
            })
        }
    }
    // Việc với hồ sơ nghe khi cuốn chỉ có MỘT hồ sơ (singleRecordActions của BookScreen.tsx): "Hồ sơ mới", "Chuyển hồ sơ", "Đổi tên hồ sơ…" ở đầu menu,
    // "Xoá hồ sơ…" ở cuối dưới vạch ngăn; nhiều hồ sơ thì nút "Hồ sơ nghe:" lo. "Đã nghe xong / Chưa nghe xong" cho cả cuốn nằm dưới các việc ấy.
    readonly property var recordRows: Records.singleActions(fullBook)
    readonly property bool loaded: fullBook.id !== undefined
    readonly property bool listening: Player.loaded && Player.bookId === root.book.bookId
    function jumpToCurrent() {
        const chapterId = root.listening ? Player.chapterId : bookDetail.point().chapterId
        if (!chapterId) return
        root.tab = 0
        const volume = (root.fullBook.volumes || []).find(item => item.chapters.some(chapter => chapter.id === chapterId))
        if (volume) bookDetail.selectedVolume = volume.id
        Later.call(root, function() {
            const row = bookDetail.chapters.rowOf(chapterId)
            if (row >= 0) list.positionViewAtIndex(row, ListView.Center)
        })
    }
    readonly property bool speaks: Api.voiceList.length > 0
    readonly property bool textOnly: fullBook.stage === "text"
    readonly property bool moreMenu: items.hasItems || root.recordRows.length > 0 || root.canToggleFinished
    // Đọc: đang nghe cuốn này thì mở đúng chương đang phát; không thì chỗ đọc đã lưu (hay chương đầu).
    function read() {
        const saved = BookText.latestReading(root.fullBook)
        reader.begin(root.book.bookId, root.listening ? Player.chapterId : saved ? saved.chapterId : -1, root.listening || !saved ? -1 : saved.index)
    }
    // "Từ đầu" / "Nghe lại từ đầu": cuốn đang nạp thì nhảy như mọi cú nhảy khác (bộ phát nhớ chỗ cũ); không thì phát từ chương đầu và
    // cho 8 giây "Quay lại chỗ cũ" khi chỗ cũ khác hẳn.
    function restart() {
        const first = bookDetail.firstPlayable()
        if (first < 0) return
        const id = root.book.bookId
        if (root.listening) { Player.jumpTo(first, 0); return }
        const before = bookDetail.point()
        Player.open(id, first, 0, true)
        if (before.chapterId !== undefined && (before.chapterId !== first || before.at > 30))
            Api.toast(S.s_dang_nghe_lai_tu_dau_5ad4fe3c, {duration: 8000, action: {label: S.s_quay_lai_cho_cu_fea69b14, run: function() { Player.open(id, before.chapterId, before.at, true) }}})
    }
    signal nowPlayingRequested()
    // Nút chính: đang phát cuốn này thì nút là "Tạm dừng", chỉ dừng. Còn lại nút là "nghe": phát rồi mở trình phát của cuốn (DESIGN.md L3b).
    function primary() {
        if (!bookDetail.hasPoint) { root.read(); return }
        if (root.listening && Player.playing) { bookDetail.activate(); return }
        if (bookDetail.finished) root.restart()
        else bookDetail.activate()
        root.openPlayerWhenLoaded()
    }
    // Cuốn vừa ra lệnh phát vào trình phát ở luồng khác: chờ nó rồi mới mở; 3 giây chưa vào (lỗi, chờ đồng ý giọng trực tuyến) thì thôi.
    property bool waitingForPlayer: false
    function openPlayerWhenLoaded() {
        waitingForPlayer = true
        playerWait.restart()
        settlePlayerWait()
    }
    function settlePlayerWait() {
        if (!waitingForPlayer || !listening) return
        waitingForPlayer = false
        playerWait.stop()
        root.nowPlayingRequested()
    }
    onListeningChanged: settlePlayerWait()
    Timer { id: playerWait; interval: 3000; onTriggered: root.waitingForPlayer = false }
    function find() { finder.begin(root.book.bookId, root.book.title || root.fullBook.title || "", root.fullBook.chapters || []) }
    readonly property bool canToggleFinished: fullBook.id !== undefined && fullBook.stage !== "text"
    readonly property bool finishedNow: Boolean(fullBook.progress && fullBook.progress.finished)
    function recordRequest(kind, dialog, record) {
        if (fullBook.id === undefined) return
        root.recordRequested(kind, {bookId: root.book.bookId, book: root.fullBook, dialog: dialog, record: record})
    }
    // Đánh dấu cả cuốn đã nghe xong / chưa (POST .../finished), ghi vào hồ sơ nghe đang hiện
    function setFinished(finished) {
        const id = root.book.bookId
        const active = Records.activeRecord(root.fullBook)
        Api.call("POST", "/api/listen/books/" + id + "/finished", active ? {finished: finished, record: active.id} : {finished: finished}, function(data, error) {
            if (error) { if (/^Hồ sơ nghe này/.test(error)) root.loadFull(); return }
            bookDetail.reload()
            root.loadFull()
            if (Api.transport) Api.transport.refreshLibrary()
        })
    }
    // Thả / bỏ tim (POST .../favorite) vào hồ sơ nghe đang hiện. Khoá bấm lặp tới khi có kết quả; tim đổi theo trạng thái máy chủ trả về.
    readonly property bool favoriteNow: Boolean(fullBook.state && fullBook.state.favorite)
    property bool hearting: false
    function setFavorite(favorite) {
        if (hearting || fullBook.id === undefined) return
        hearting = true
        const id = root.book.bookId
        const active = Records.activeRecord(root.fullBook)
        Api.call("POST", "/api/listen/books/" + id + "/favorite", active ? {favorite: favorite, record: active.id} : {favorite: favorite}, function(data, error) {
            root.hearting = false
            if (error) { if (/^Hồ sơ nghe này/.test(error)) root.loadFull(); return }
            root.loadFull()
            if (Api.transport) Api.transport.refreshLibrary()
        })
    }
    // Menu "Thêm" (ActionMenu "Việc với sách" của web): các việc với hồ sơ nghe, đã nghe xong, các mục sửa sách.
    Popover {
        id: more
        objectName: "bookMoreMenu"
        Accessible.name: S.s_viec_voi_sach_9582a854
        anchorItem: moreButton
        panelWidth: 280
        pad: Theme.s8
        Column {
            id: columnOfMenuRow
            width: parent.width
            Repeater {
                model: root.recordRows.filter(row => !row.danger)
                MenuRow {
                    required property var modelData
                    objectName: "recordRow." + modelData.key
                    width: columnOfMenuRow.width
                    icon: modelData.icon
                    text: modelData.label
                    onClicked: { more.close(); root.recordRequest(modelData.key, modelData.dialog, null) }
                }
            }
            MenuRow {
                objectName: "menuFinished"
                Reveal { shown: root.canToggleFinished }
                width: parent.width
                height: visible ? implicitHeight : 0
                icon: "check-check"
                text: root.finishedNow ? S.s_chua_nghe_xong_6b821209 : S.s_da_nghe_xong_d276b702
                onClicked: { more.close(); root.setFinished(!root.finishedNow) }
            }
            EditBookItems {
                id: items
                width: parent.width
                book: root.fullBook
                onEditRequested: { more.close(); root.editRequested(root.fullBook) }
                onSaveRequested: { more.close(); root.saveRequested(root.fullBook) }
                onSaveAsRequested: { more.close(); root.saveAsRequested(root.fullBook) }
            }
            Item {
                Reveal { shown: root.recordRows.some(row => row.danger) }
                width: parent.width
                height: visible ? 9 : 0
                Rectangle { y: 4; width: parent.width; height: 1; color: Theme.line }
            }
            Repeater {
                model: root.recordRows.filter(row => row.danger)
                MenuRow {
                    required property var modelData
                    objectName: "recordRow." + modelData.key
                    width: columnOfMenuRow.width
                    icon: modelData.icon
                    text: modelData.label
                    danger: true
                    onClicked: { more.close(); root.recordRequest(modelData.key, modelData.dialog, null) }
                }
            }
        }
    }
    // Nhiều hồ sơ: danh sách của nút "Hồ sơ nghe:" (RecordMenu)
    Popover {
        id: recordMenu
        objectName: "recordMenu"
        anchorItem: recordChip
        panelWidth: 288
        pad: 6
        RecordMenu {
            width: parent.width
            book: root.fullBook
            onActivate: record => {
                recordMenu.close()
                if (!record.active) root.recordRequest("activate", null, record)
            }
            onAction: dialog => { recordMenu.close(); root.recordRequest(dialog.kind, dialog, null) }
        }
    }
    // Menu chương dùng cùng màn đọc với Thư viện và Đang nghe.
    property var menuChapter: null          // {chapterId, title, subtitle, fullTitle, playable, done}
    readonly property bool canRename: Logic.canEditLayer(fullBook.capabilities)
    // Chapters | History | Cast | Music. Text-only books omit Cast; music is never a chapter footer.
    property int tab: 0
    readonly property bool hasCast: fullBook.id !== undefined && fullBook.stage !== "text"
    readonly property var tabLabels: hasCast ? [S.s_chuong_2d157977, S.s_lich_su_0a235708, S.s_nhan_vat_d4940c17, S.s_nhac_0e4413e9] : [S.s_chuong_2d157977, S.s_lich_su_0a235708, S.s_nhac_0e4413e9]
    readonly property int musicIndex: hasCast ? 3 : 2
    readonly property int paneIndex: Math.min(tab, tabLabels.length - 1)
    property int previousPaneIndex: 0
    property int paneDirection: 1
    onPaneIndexChanged: { paneDirection = paneIndex >= previousPaneIndex ? 1 : -1; previousPaneIndex = paneIndex }
    property alias transitionCover: cover
    // Việc sửa dàn nhân vật theo khả năng của cuốn (BookScreen.tsx: editable / waiting / workshop): đổi tên - mọi cuốn sửa được; giới tính và gộp - cuốn chờ
    // Studio (file .abook) hay cuốn có xưởng; đổi giọng, bỏ gộp, đổi giọng người kể - cuốn có xưởng (bản Qt chưa có Studio nên làm ngay ở đây). Cuốn của máy khác: chỉ nghe.
    readonly property bool remote: Boolean(root.book.remote)
    readonly property bool workshop: Boolean(fullBook.capabilities && fullBook.capabilities.workshop)
    readonly property bool castWaiting: canRename && !workshop && !remote
    readonly property var castCaps: ({
        rename: canRename && !remote,
        merge: canRename && !remote,
        gender: canRename && !remote,
        voice: canRename && workshop && !remote,
        unmerge: canRename && workshop && !remote,
        narrator: canRename && workshop && !remote,
        waiting: castWaiting})
    // Người của các chương sau chỗ đang nghe ẩn tới khi bấm "Hiện chương sau" (không lộ nội dung chưa nghe tới)
    readonly property var castUntil: Player.loaded && Player.bookId === root.book.bookId ? Player.chapterId
        : (fullBook.state && fullBook.state.last ? fullBook.state.last.chapterId : undefined)
    readonly property var castReached: fullBook.chapters && fullBook.chapters.length ? Cast.reachedTitles(fullBook.chapters, castUntil) : null
    function openCastMenu(anchor, person) { castMenu.openFor(anchor, person) }
    function castRequest(kind, person) {
        if (kind === "unmerge") { castUnmerge.run(root.book.bookId, person); return }
        const data = {bookId: root.book.bookId, person: person, waiting: castWaiting}
        if (kind === "merge") data.people = castList.characters
        root.castRequested(kind, data)
    }
    CastUnmerge { id: castUnmerge }
    function openChapterMenu(anchor, row) {
        menuChapter = row
        chapterMenu.anchorItem = anchor
        chapterMenu.show()
    }
    // Đã nghe xong / Chưa nghe: ghi vào hồ sơ nghe đang hiện (shownRecord), rồi nạp lại trang và thư viện
    function setChapterDone(chapterId, done) {
        const id = root.book.bookId
        const records = root.fullBook.records || []
        const active = records.filter(r => r.active)[0]
        const body = active ? {done: done, record: active.id} : {done: done}
        Api.call("POST", "/api/listen/books/" + id + "/chapters/" + chapterId + "/done", body, function(data, error) {
            if (error) { if (/^Hồ sơ nghe này/.test(error)) root.loadFull(); return }
            bookDetail.reload()
            if (Api.transport) Api.transport.refreshLibrary()
        })
    }
    Popover {
        id: chapterMenu
        objectName: "chapterMenu"
        panelWidth: 220
        pad: 6
        onExitFinished: { root.menuChapter = null; anchorItem = null }
        Loader {
            objectName: "chapterMenuContent"
            width: parent.width
            active: chapterMenu.contentAlive
            sourceComponent: Column {
            width: parent.width
            readonly property var c: root.menuChapter || ({})
            // Cao đúng tổng các hàng đang hiện: bảng nổi đo chỗ (mở lên hay xuống) ngay lúc mở, khi `visible` của hàng còn đọc ra false
            height: Theme.buttonHeight * (1 + (c.playable ? 2 : 0) + (root.canRename ? 1 : 0))
            MenuRow {
                objectName: "chapterRead"
                width: parent.width; icon: "book-open"; text: S.s_doc_chuong_nay_5d5272d3
                onClicked: { chapterMenu.close(); reader.begin(root.book.bookId, parent.c.chapterId) }
            }
            MenuRow { id: chapterFromStart;
                objectName: "chapterFromStart"
                Reveal { shown: Boolean(chapterFromStart.parent.c.playable) }
                width: parent.width
                icon: "play"
                text: S.s_nghe_tu_dau_chuong_06c66bfc
                onClicked: { chapterMenu.close(); Player.open(root.book.bookId, parent.c.chapterId, 0, true) }
            }
            MenuRow { id: chapterDone;
                objectName: "chapterDone"
                Reveal { shown: Boolean(chapterDone.parent.c.playable) }
                width: parent.width
                icon: parent.c.done ? "circle-dashed" : "check-check"
                text: parent.c.done ? S.s_chua_nghe_2fbea4c8 : S.s_da_nghe_xong_d276b702
                onClicked: { chapterMenu.close(); root.setChapterDone(parent.c.chapterId, !parent.c.done) }
            }
            MenuRow {
                objectName: "chapterRename"
                Reveal { shown: root.canRename }
                width: parent.width
                icon: "text-cursor-input"
                text: S.s_doi_ten_chuong_4c534649
                onClicked: {
                    chapterMenu.close()
                    const c = parent.c
                    const original = (root.fullBook.chapters || []).find(chapter => chapter.id === c.chapterId)
                    root.renameRequested(root.fullBook, {id: c.chapterId, title: c.title, subtitle: c.subtitle, fullTitle: c.fullTitle,
                                         sourceTitle: original ? original.sourceTitle : ""})
                }
            }
        }
        }
    }
    // Menu "…" của một người ở tab Nhân vật (CastMenu, dùng chung với Studio)
    CastMenu {
        id: castMenu
        caps: root.castCaps
        onPicked: (kind, person) => root.castRequest(kind, person)
    }
    Item {
        id: stage
        objectName: "bookStage"
        opacity: bookDetail.status === "failed" && !root.loaded ? 0 : 1
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.motionMedium } }
        x: (parent.width - width) / 2
        y: header.height + Theme.s16
        width: parent.width - 2 * Theme.margin + (root.compositionWidth - (parent.width - 2 * Theme.margin)) * root.split
        height: parent.height - y - Theme.s16

        Item {
            id: summary
            objectName: "bookSummary"
            width: stage.width + (root.leftWidth - stage.width) * root.summaryT
            height: Math.max(cover.height, info.y + info.height)
            CoverView {
                id: cover
                objectName: "bookCover"
                height: root.compactCoverH + (root.wideCoverH - root.compactCoverH) * root.summaryT
                width: height / Theme.coverRatio
                x: 0
                coverKey: root.book.coverKey || ""
                title: root.book.title || ""
                radius: Theme.radiusCover
                // Cuốn đang nạp: bấm bìa mở trình phát (DESIGN.md L3b).
                Interactive {
                    objectName: "bookCoverOpen"
                    Reveal { shown: root.listening }
                    anchors.fill: parent
                    ringRadius: Theme.radiusCover
                    Accessible.role: Accessible.Button
                    Accessible.name: S.s_mo_man_hinh_dang_nghe_2426b4ad
                    tip: S.s_mo_man_hinh_dang_nghe_2426b4ad
                    onClicked: root.nowPlayingRequested()
                }
            }
            Column {
                id: info
                objectName: "bookInfo"
                x: (cover.width + Theme.s24) * (1 - Math.max(0, (root.summaryT - 0.2) / 0.8))
                y: (cover.height + Theme.s16) * Math.min(1, root.summaryT / 0.2)
                width: summary.width - x
                spacing: Theme.s4 + (Theme.s8 - Theme.s4) * root.summaryT

                Text {
                    objectName: "bookTitle"
                    opacity: root.transitionReveal(Theme.bookTitleDelay)
                    transform: Translate { y: Theme.reduceMotion ? 0 : Theme.bookDrift * (1 - root.transitionReveal(Theme.bookTitleDelay)) }
                    width: parent.width
                    text: TextWrap.pretty(root.book.title || "")
                    color: Theme.text
                    wrapMode: Text.Wrap
                    lineHeight: 1.15
                    font.pixelSize: Theme.sizeSection + (Theme.sizeTitlePhone - Theme.sizeSection) * root.summaryT
                    font.weight: Theme.weightBold
                }
                BookMetadataDetails { width: parent.width; book: root.fullBook }
                // Mỗi cụm giữa hai "·" là một khối: Flow chỉ xuống hàng giữa hai khối ("5 giờ 45 phút" không gãy), khối dài hơn cả hàng mới gãy bên trong (FlowDetail).
                Flow { id: bookMeta;
                    objectName: "bookMeta"
                    readonly property var parts: BookText.metaParts(root.book.detail, root.book.chapters > 0 ? root.book.chapters + S.s_chuong_9e6a01dc : "")
                    Reveal { shown: bookMeta.parts.length > 0 }
                    width: parent.width
                    spacing: Theme.s4
                    Repeater {
                        model: parent.parts
                        FlowDetail {
                            required property string modelData
                            detail: modelData
                            color: Theme.text3
                        }
                    }
                }
                // Tình trạng của cuốn: một dòng chữ nhỏ (chỉ có chữ / chưa đủ chương), không hộp, không viên thuốc màu.
                Text { id: bookStatusLine;
                    objectName: "bookStatusLine"
                    Reveal { shown: bookStatusLine.text !== "" }
                    width: parent.width
                    text: root.loaded ? BookText.statusLine(root.fullBook, root.speaks) : ""
                    color: Theme.text2
                    wrapMode: Text.Wrap
                    font.pixelSize: Theme.sizeBodySmall
                }
                Item { width: 1; height: Theme.s8 * root.summaryT }
                Rectangle {          // tiến độ mảnh ("Đã nghe")
                    objectName: "bookProgress"
                    Reveal { shown: root.loaded && !root.textOnly }
                    width: Math.min(parent.width, 448)
                    height: 4
                    radius: height / 2
                    color: Theme.sunken
                    Accessible.role: Accessible.ProgressBar
                    Accessible.name: S.s_da_nghe_1e0f8d88
                    readonly property var progress: BookText.progressOf(root.fullBook)
                    Rectangle {
                        width: parent.width * Math.max(0, Math.min(1, Number(parent.progress.fraction || 0)))
                        height: parent.height
                        radius: parent.radius
                        color: parent.progress.finished ? Theme.success : Theme.accent
                        // Phần tô theo giá trị tự đổi: vẽ thẳng, không Behavior (luật chủ sách 30-10; điện thoại native cũng vậy)
                    }
                }
                Text {
                    objectName: "bookProgressLine"
                    Reveal { shown: root.loaded && !root.textOnly }
                    width: parent.width
                    font.features: {"tnum": 1} // tnum-ok: heard and remaining listening time
                    text: root.loaded ? BookText.progressLine(root.fullBook, root.listening, Player.error !== "") : ""
                    color: Theme.text2
                    wrapMode: Text.Wrap
                    font.pixelSize: Theme.sizeCaption
                }
                Item {          // "Hồ sơ nghe: {tên}" (chỉ khi cuốn có từ hai hồ sơ)
                    Reveal { shown: Records.hasPicker(root.fullBook) }
                    width: parent.width
                    height: visible ? recordChip.height + Theme.s4 : 0
                    RecordChip {
                        id: recordChip
                        objectName: "recordChip"
                        y: Theme.s4
                        maxWidth: parent.width
                        name: Records.activeRecord(root.fullBook) ? Records.activeRecord(root.fullBook).name || "" : ""
                        onClicked: recordMenu.toggle()
                    }
                }
                Item { width: 1; height: Theme.s8 * root.summaryT }
                // Đúng MỘT nút chính: nghe (hay nghe tiếp) - sách không nghe được ở máy này thì "Đọc"; nghe hết phần đã có thì một dòng thay nút.
                // Chương không lấy được (máy chủ không trả danh sách chương) mà sách có: vẫn đọc / tìm / "Thêm" được.
                // Bố cục rộng: một cột như web. Bố cục vừa (bìa nhỏ cạnh chữ, danh sách chương ở dưới): web cuộn cả trang còn ở đây danh sách
                // chương có khung riêng, nên khi đủ chỗ thì hàng nút phụ đứng cạnh nút chính để phần trên không ăn mất chỗ của chương.
                Grid {
                    id: actions
                    opacity: root.transitionReveal(Theme.bookActionDelay)
                    transform: Translate { y: Theme.reduceMotion ? 0 : Theme.bookDrift * (1 - root.transitionReveal(Theme.bookActionDelay)) }
                    objectName: "bookActions"
                    Reveal { shown: bookDetail.status === "ready" || (bookDetail.status === "failed" && root.loaded) }
                    width: parent.width
                    columns: split ? 2 : 1
                    rowSpacing: Theme.s12
                    columnSpacing: Theme.s16
                    verticalItemAlignment: Grid.AlignVCenter
                    // Một cột: nút chính và hàng phụ cùng bề rộng (ít nhất 256, không hẹp hơn chữ nút chính, đủ cho mọi nút phụ ở bề rộng
                    // tự nhiên - năm nút có tim không tràn); hai đầu hàng phụ thẳng hai mép nút chính.
                    // Hai cột (bố cục vừa): hàng phụ rộng theo các nút của nó, nút chính lấy phần còn lại (ít nhất 240, chữ dài thì xuống dòng).
                    readonly property real secondaryWidth: Math.max(256, secondary.used)
                    readonly property real primaryWidth: width - secondaryWidth - Theme.s16
                    readonly property bool split: !root.expanded && primaryWidth >= 240
                    readonly property real rowWidth: Math.min(width, Math.max(256, primaryButton.implicitWidth, secondaryWidth))
                    Text {
                        objectName: "bookCaughtUp"
                        Reveal { shown: bookDetail.caughtUp }
                        width: actions.split ? Math.max(0, parent.width - actions.secondaryWidth - actions.columnSpacing) : parent.width
                        text: S.s_da_nghe_het_phan_da_co_chuong_moi_se_hien_4b18ca13
                        color: Theme.text2
                        wrapMode: Text.Wrap
                        font.pixelSize: Theme.sizeBodySmall
                    }
                    Button {
                        id: primaryButton
                        objectName: "bookPrimary"
                        Reveal { shown: !bookDetail.caughtUp }
                        size: "lg"
                        wrap: true
                        width: actions.split ? actions.primaryWidth : actions.rowWidth          // web: cột w-fit min-w-[16rem], nút giãn bằng cột
                        text: bookDetail.hasPoint ? bookDetail.primaryText : BookText.readLabel(root.fullBook, root.listening)
                        icon: bookDetail.hasPoint ? bookDetail.primaryIcon : "book-open"
                        onActivated: root.primary()
                    }
                    // Hàng phụ "Việc với sách": luôn cùng chỗ, cùng thứ tự - nút chưa dùng được thì mờ đi chứ không biến mất; hai đầu thẳng hai mép nút chính.
                    Item {
                        objectName: "bookSecondary"
                        width: actions.split ? actions.secondaryWidth : actions.rowWidth
                        height: secondary.height
                        Accessible.role: Accessible.Grouping
                        Accessible.name: S.s_viec_voi_sach_9582a854
                        Row {
                            id: secondary
                            readonly property var shown: [readButton, findButton, restartButton, heartButton, moreButton].filter(b => b.visible)
                            readonly property real used: shown.reduce((sum, b) => sum + b.width, 0)
                            spacing: shown.length > 1 ? Math.max(0, (parent.width - used) / (shown.length - 1)) : 0
                            ActionButton {
                                id: readButton
                                objectName: "bookRead"
                                Reveal { shown: bookDetail.hasPoint || bookDetail.caughtUp }
                                icon: "book-open"
                                label: S.s_doc_5709880c
                                Accessible.name: BookText.readLabel(root.fullBook, root.listening)
                                onClicked: root.read()
                            }
                            ActionButton {
                                id: findButton
                                objectName: "bookFind"
                                icon: "search"
                                label: S.s_tim_bbe47492
                                Accessible.name: S.s_tim_chu_trong_sach_7bc2c2ee
                                enabled: (root.fullBook.chapters || []).length > 0
                                onClicked: root.find()
                            }
                            ActionButton {
                                id: restartButton
                                objectName: "bookRestart"
                                Reveal { shown: !root.textOnly || bookDetail.hasPoint }
                                icon: "rotate-ccw"
                                label: S.s_tu_dau_89ef6d78
                                Accessible.name: S.s_nghe_lai_tu_dau_e251d632
                                enabled: bookDetail.started && bookDetail.hasPoint && !bookDetail.finished
                                onClicked: root.restart()
                            }
                            ActionButton {
                                id: heartButton
                                objectName: "bookFavorite"
                                icon: root.favoriteNow ? "heart-filled" : "heart"
                                label: S.s_heart_favorite
                                Accessible.name: root.favoriteNow ? S.s_heart_unfavorite : S.s_heart_favorite
                                active: root.favoriteNow
                                enabled: root.fullBook.id !== undefined
                                pending: root.hearting
                                onClicked: root.setFavorite(!root.favoriteNow)
                            }
                            ActionButton {
                                id: moreButton
                                objectName: "bookMore"
                                Reveal { shown: root.moreMenu }
                                icon: "ellipsis"
                                label: S.s_them_dd92626f
                                Accessible.name: S.s_them_tuy_chon_a0b4bb6e
                                active: more.open
                                onClicked: more.toggle()
                            }
                        }
                    }
                }
            }
        }
        Item {
            id: chapterRegion
            objectName: "bookChapterRegion"
            x: (root.leftWidth + Theme.s32) * root.summaryT
            y: Math.max(root.stackedHeight, summary.height + Theme.s24) * (1 - root.chapterT)
            width: Math.min(stage.width - x, Theme.listMeasure)
            height: Math.max(0, stage.height - y)
            PageSwitch {
                id: tabs
                objectName: "bookTabs"
                label: S.s_muc_cua_sach_37e9b664
                labels: root.tabLabels
                index: root.paneIndex
                onPicked: index => root.tab = index
            }
            Collapse {
                id: jumpSection
                y: tabs.height; width: parent.width
                open: root.paneIndex === 0 && (root.listening || bookDetail.hasPoint)
                Button {
                    objectName: "bookJumpCurrent"
                    width: parent.width; text: S.s_dang_nghe_9310d8cf; icon: "arrow-down"; kind: "ghost"
                    onActivated: root.jumpToCurrent()
                }
            }
            readonly property real headHeight: tabs.height + jumpSection.height
            readonly property int fade: Theme.reduceMotion ? Math.min(Theme.motionFast, 120) : Theme.motionMedium
            ListView {
                id: list
                objectName: "bookChapters"
                y: chapterRegion.headHeight + Theme.s8
                width: parent.width
                height: Math.max(0, parent.height - y)
                clip: true
                opacity: root.paneIndex === 0 && !root.volumePicker ? 1 : 0
                transform: Translate { x: Theme.reduceMotion ? 0 : (root.paneIndex === 0 ? root.paneDirection : -root.paneDirection) * (1 - list.opacity) * 24 }
                visible: opacity > 0
                enabled: root.paneIndex === 0 && !root.volumePicker
                Behavior on opacity { NumberAnimation { duration: chapterRegion.fade } }
                model: bookDetail.chapters
                reuseItems: true
                cacheBuffer: 0
                header: Item {
                    width: list.width
                    height: (root.fullBook.volumes || []).length > 1 ? volumeHeading.implicitHeight + Theme.s12 : 0
                    Column {
                        id: volumeHeading
                        width: parent.width; spacing: Theme.s8; visible: parent.height > 0
                        Button { objectName: "bookVolumeBack"; text: S.s_volumes; kind: "ghost"; onClicked: bookDetail.selectedVolume = -1 }
                        Text {
                            objectName: "bookVolumeTitle"
                            width: parent.width
                            text: TextWrap.keepDots((root.fullBook.volumes || []).find(v => v.id === bookDetail.selectedVolume)?.title || "")
                            color: Theme.text; font.pixelSize: Theme.sizeBody; font.weight: Theme.weightMedium; wrapMode: Text.Wrap
                        }
                    }
                }
                boundsBehavior: Flickable.StopAtBounds
                bottomMargin: Theme.s16
                delegate: ChapterRow {
                    id: row
                    opacity: root.transitionReveal(Theme.bookListDelay)
                    transform: Translate { y: Theme.reduceMotion ? 0 : Theme.bookDrift * (1 - root.transitionReveal(Theme.bookListDelay)) }
                    required property var model
                    readonly property int chapterId: model.chapterId
                    onPooling: if (chapterMenu.anchorItem && root.menuChapter && root.menuChapter.chapterId === chapterId) {
                        chapterMenu.close()
                        chapterMenu.anchorItem = null
                        list.forceActiveFocus()
                    }
                    objectName: "bookChapterRow"
                    width: list.width
                    title: model.title
                    subtitle: model.subtitle
                    length: model.length
                    status: model.status
                    playable: model.playable
                    done: model.done
                    current: model.current
                    progress: model.progress
                    fullTitle: model.fullTitle
                    hasMenu: true
                    menuOpen: chapterMenu.open && root.menuChapter !== null && root.menuChapter.chapterId === model.chapterId
                    opensPlayer: model.current && model.playable && root.listening
                    Accessible.name: model.playable ? row.opensPlayer ? S.s_mo_man_hinh_dang_nghe_2426b4ad : S.s_nghe_0_42d1e966(model.fullTitle) : S.s_doc_0_2e6ee219(model.fullTitle)
                    onToggleRequested: bookDetail.playChapter(model.chapterId)
                    onClicked: {
                        if (row.onMenuButton) return
                        if (row.opensPlayer) root.nowPlayingRequested()
                        else if (model.playable) bookDetail.playChapter(model.chapterId)
                        else reader.begin(root.book.bookId, model.chapterId)
                    }
                    onMenuRequested: anchor => root.openChapterMenu(anchor, {chapterId: model.chapterId, title: model.title, subtitle: model.subtitle,
                        fullTitle: model.fullTitle, playable: model.playable, done: model.done})
                }
                SmoothWheel { flick: list }
                Scrollbar { target: list }
            }
            ScrollEdges {
                x: list.x; y: list.y; width: list.width; height: list.height
                target: list
                opacity: list.opacity
                visible: list.visible
            }
            ListView {
                id: volumeList
                objectName: "bookVolumes"
                y: chapterRegion.headHeight + Theme.s8
                width: parent.width
                height: Math.max(0, parent.height - y)
                clip: true
                model: root.fullBook.volumes || []
                opacity: root.paneIndex === 0 && root.volumePicker ? 1 : 0
                visible: opacity > 0
                enabled: root.paneIndex === 0 && root.volumePicker
                Behavior on opacity { NumberAnimation { duration: chapterRegion.fade } }
                delegate: Item {
                    required property var modelData
                    width: volumeList.width
                    objectName: "bookVolume_" + modelData.id
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.title
                    Accessible.onPressAction: bookDetail.selectedVolume = modelData.id
                    // Như hàng quyển của web (p-3, items-center: cao tối thiểu 84 + 2 x 12) và Android (dọc 12, CenterVertically): bìa và chữ
                    // canh giữa hàng, đệm 12. Bìa 56x84 bo Theme.radiusCover (DESIGN.md "12 bìa/ảnh", cả web và Android), quyển không ảnh dùng
                    // bìa sách, sách không ảnh thì bìa vẽ chỉ ghi chữ cái đầu tên sách; tên quyển đậm vừa; thanh "Đã nghe" 8 px bo tròn cách
                    // dòng số chương 8 px, dưới 2 % không tô và chạy dần khi đổi (LevelBar.progress).
                    height: Math.max(84, volumeInfo.implicitHeight) + Theme.s24
                    readonly property real heard: BookText.volumeProgress(root.fullBook, modelData)
                    CoverView {
                        objectName: "bookVolumeCover"
                        x: Theme.s12; y: Math.round((parent.height - height) / 2); width: 56; height: 84
                        radius: Theme.radiusCover
                        initials: true
                        title: modelData.cover ? modelData.title : root.book.title || ""
                        coverKey: modelData.cover ? root.book.bookId + "/" + (modelData.cover.version || 0) + "/volumes/" + modelData.id : root.book.coverKey || ""
                    }
                    Column {
                        id: volumeInfo
                        x: Theme.s12 + 56 + Theme.s16; y: Math.round((parent.height - height) / 2); width: parent.width - x - Theme.s12
                        Text { objectName: "bookVolumeName"; width: parent.width; text: TextWrap.keepDots(modelData.title); color: Theme.text; font.pixelSize: Theme.sizeBody; font.weight: Theme.weightMedium; wrapMode: Text.Wrap }
                        ClockLabel { width: parent.width; text: S.s_volume_progress((modelData.chapters || []).length, Math.round(volumeInfo.parent.heard * 100)); color: Theme.text2; font.pixelSize: Theme.sizeBodySmall; wrapMode: Text.Wrap }
                        Item { width: 1; height: Theme.s8 }
                        LevelBar {
                            objectName: "bookVolumeProgress"
                            width: parent.width
                            height: 8
                            score: volumeInfo.parent.heard
                            progress: true
                            label: S.s_da_nghe_1e0f8d88
                        }
                    }
                    TapHandler { onTapped: bookDetail.selectedVolume = modelData.id }
                }
                Scrollbar { target: volumeList }
            }
            HistoryList {
                id: historyList
                y: chapterRegion.headHeight + Theme.s8
                width: parent.width
                height: Math.max(0, parent.height - y)
                bookId: root.book.bookId || ""
                active: root.paneIndex === 1
                chapters: root.fullBook.chapters || []
                opacity: root.paneIndex === 1 ? 1 : 0
                transform: Translate { x: Theme.reduceMotion ? 0 : (root.paneIndex === 1 ? root.paneDirection : -root.paneDirection) * (1 - historyList.opacity) * 24 }
                visible: opacity > 0
                enabled: root.paneIndex === 1
                Behavior on opacity { NumberAnimation { duration: chapterRegion.fade } }
                onPlay: (chapterId, seconds) => Player.open(root.book.bookId, chapterId, seconds, true)
            }
            CastList {
                id: castList
                y: chapterRegion.headHeight + Theme.s8
                width: parent.width
                height: Math.max(0, parent.height - y)
                bookId: root.book.bookId || ""
                active: root.hasCast && root.paneIndex === 2
                caps: root.castCaps
                reached: root.castReached
                opacity: root.hasCast && root.paneIndex === 2 ? 1 : 0
                transform: Translate { x: Theme.reduceMotion ? 0 : (root.paneIndex === 2 ? root.paneDirection : -root.paneDirection) * (1 - castList.opacity) * 24 }
                visible: opacity > 0
                enabled: root.hasCast && root.paneIndex === 2
                Behavior on opacity { NumberAnimation { duration: chapterRegion.fade } }
                onRequest: (kind, person) => root.castRequest(kind, person)
                onMenuRequested: (anchor, person) => root.openCastMenu(anchor, person)
            }
            Loader {
                objectName: "bookMusicPane"
                y: chapterRegion.headHeight + Theme.s8
                width: parent.width
                height: Math.max(0, parent.height - y)
                active: root.paneIndex === root.musicIndex
                sourceComponent: MusicBookSection { bookId: root.book.bookId || "" }
            }
        }
    }
    ChapterReader { id: reader }
    FindInBook {
        id: finder
        onPicked: hit => reader.begin(root.book.bookId, hit.chapterId, hit.sentence, root.listening && Player.playing, true)
    }
    // Không tìm thấy sách này (đã chuyển thư mục / đã xoá): cả trang thành màn trống, nút ← vẫn ở trên.
    EmptyState {
        objectName: "bookMissing"
        anchors.top: header.bottom; anchors.topMargin: 0
        fillHeight: root.height - header.y - header.height     // cả trang thành màn trạng thái: khối đứng giữa (web `fill`)
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(parent.width - 2 * Theme.margin, 560)
        opacity: bookDetail.status === "failed" && !root.loaded ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.motionMedium } }
        icon: "book-open-text"
        title: S.s_khong_tim_thay_sach_nay_0836038e
        text: S.s_sach_co_the_da_bi_chuyen_sang_thu_muc_khac_b74249d0
        Button { objectName: "bookMissingBack"; text: S.s_ve_thu_vien_7bb3f8c2; onActivated: Nav.back() }
    }
}
