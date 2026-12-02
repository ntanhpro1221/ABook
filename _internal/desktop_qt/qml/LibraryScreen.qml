import "UiStrings.js" as S
import QtQuick
import ABook
import "LibraryLogic.js" as LibraryLogic

// Thư viện: lưới bìa luôn mở (DESIGN.md mục 7). Số cột tự giãn để bìa rộng 160-200 px theo cửa sổ; bàn phím di chuyển giữa các ô,
// Enter mở trang sách, F5 tải lại. Lưới chỉ dựng ô đang thấy; bìa giải mã ngoài luồng giao diện đúng cỡ hiển thị.
FocusScope {
    id: root
    signal openBook(var book, var sourceItem)
    signal addRequested(var paths)
    signal openFileRequested()
    signal studioRequested()
    signal readRequested(var book)
    property bool fileOpening: false

    readonly property real avail: Math.max(0, width - 2 * Theme.margin)
    readonly property int gap: Theme.s24
    readonly property int cols: Math.max(1, Math.min(Math.floor((avail + gap) / (Theme.coverMin + gap)), Math.ceil((avail + gap) / (Theme.coverMax + gap))))
    property real coverW: Math.min(Theme.coverMax, (avail - (cols - 1) * gap) / cols)
    Behavior on coverW {
        NumberAnimation {
            duration: Theme.reduceMotion ? 0 : Theme.motionMedium
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.easeStandard
        }
    }
    readonly property real cellW: coverW + gap
    // Every section uses the same column frame, including a partially filled
    // final row. The number of books never changes the row's leading edge.
    readonly property real contentW: cols * cellW - gap
    readonly property real contentX: (width - contentW) / 2
    readonly property bool failed: Backend.state === Backend.Failed
    readonly property bool loading: !failed && !Backend.libraryLoaded
    readonly property int total: Backend.library.count
    // Mutable bookkeeping is private to this screen and never a query input.
    property var snapshotState: ({revision: -1, rows: []})
    property var books: readBooks()
    function readBooks() {
        const model = Backend.library, revision = model.revision, size = model.count
        const state = snapshotState
        const incremental = model.changedRows !== undefined && state.revision === revision - 1
        const rows = incremental ? state.rows.slice(0, size) : new Array(size)
        const changed = incremental ? model.changedRows : Array.from({length: size}, (_, i) => i)
        for (const i of changed) {
            const b = model.book(i)
            rows[i] = Object.assign({}, b, {bookId: b.bookId || b.id || String(i)})
        }
        state.revision = revision; state.rows = rows
        return rows
    }
    property string filter: "all"
    property string query: ""
    property int queryGeneration: 0
    property var pendingQuery: ({generation: 0, text: ""})
    function queueQuery(text) {
        // Small shelves already fit a UI turn; keep their immediate response.
        if (books.length <= 200) { cancelQuery(); query = text; return }
        pendingQuery = {generation: ++queryGeneration, text: text}
        queryDelay.restart()
    }
    function cancelQuery() { ++queryGeneration; queryDelay.stop() }
    onQueryChanged: cancelQuery()
    Timer {
        id: queryDelay
        interval: 30
        onTriggered: if (root.pendingQuery.generation === root.queryGeneration) root.query = root.pendingQuery.text
    }
    property string sortOrder: "recent"
    readonly property var sortOptions: [{value: "recent", label: S.s_nghe_gan_day_2b222d97}, {value: "title", label: S.s_ten_sach_d54846eb}, {value: "author", label: S.s_tac_gia_0ec4731b}, {value: "added", label: S.s_moi_them_bcc59d6f}]
    property var indexState: ({value: null})
    readonly property var searchIndex: {
        const index = LibraryLogic.prepare(books, indexState.value)
        indexState.value = index
        return index
    }
    readonly property var filtered: LibraryLogic.select(searchIndex, filter, query, sortOrder)
    readonly property var sections: LibraryLogic.sections(filtered)
    readonly property var twins: LibraryLogic.twinIds(books)
    property var shownSections: []
    // JSON, not a "\u0000" separator: qmlcachegen cuts the AOT C++ at a NUL inside a string literal and the build breaks.
    function selectionKey() { return JSON.stringify([filter, query, sortOrder]) }
    property string appliedSelection: '["all","","recent"]'
    readonly property int count: shownSections.length
    property real contentOpacity: !loading && !failed && !libraryError ? 1 : 0
    Behavior on contentOpacity { NumberAnimation { duration: Theme.motionMedium } }
    readonly property var continuing: LibraryLogic.listening(books, Player.loaded ? Player.bookId : "")
    function shapeOf(list) { return list.map(s => s.key + ":" + s.books.map(b => b.bookId).join(",")).join("|") }
    readonly property real resultProgress: resultSlide.phase
    property int resultDirection: 1
    property int appliedFilter: 0
    readonly property var filterOrder: ["all", "listening", "new", "finished", "favorite"]
    function selectedFilterIndex() { return filterOrder.indexOf(filter) }
    readonly property int filterIndex: selectedFilterIndex()
    function applyResults() {
        const selection = selectionKey()
        const changed = selection !== appliedSelection
        const previousY = list.contentY
        const focusedKey = shownSections[current] ? shownSections[current].key : ""
        shownSections = sections
        if (changed) { current = 0; list.positionViewAtBeginning() }
        else {
            const restored = shownSections.findIndex(section => section.key === focusedKey)
            current = restored >= 0 ? restored : Math.min(current, Math.max(0, shownSections.length - 1))
            list.contentY = previousY
        }
        appliedSelection = selection
        appliedFilter = selectedFilterIndex()
    }
    onSectionsChanged: {
        const selection = selectionKey()
        if (selection === appliedSelection && shapeOf(sections) === shapeOf(shownSections)) { shownSections = sections; return }
        resultDirection = selectedFilterIndex() >= appliedFilter ? 1 : -1
        if (!resultViewport.width || !resultViewport.height || loading) {
            resultSlide.complete()
            applyResults()
            return
        }
        // Shared demand capture keeps the old page painted until readback;
        // its image is owned only for the transition, never while idle.
        resultSlide.change(function() { root.applyResults() }, resultDirection < 0)
    }
    readonly property bool libraryError: Backend.library.error !== ""
    property int current: 0              // ô đang giữ tiêu điểm bàn phím (chỉ số trong danh sách)
    property alias list: list

    // Changing the grid's column count replaces its numeric ListView model.
    // Restore the live viewport after that reset rather than jumping to row 0.
    onColsChanged: {
        if (resultSlide.running) return
        const previousY = list.contentY
        const selection = appliedSelection
        Later.call(root, function() { if (!resultSlide.running && root.appliedSelection === selection) list.contentY = previousY })
    }

    function select(index) {
        current = Math.max(0, Math.min(count - 1, index))
        list.positionViewAtIndex(Math.floor(current / cols), ListView.Contain)
    }

    ScreenHeader {
        id: header
        objectName: "libraryHeader"
        x: root.contentX
        width: root.contentW
        title: S.s_thu_vien_58145555
        subtitle: root.loading || root.failed || root.total === 0 ? "" : root.filtered.length + S.s_cuon_421f8494
        Button { opacity: root.total > 0 ? 1 : 0; enabled: opacity > 0; text: S.s_them_sach_2a9d3708; icon: "plus"; kind: "ghost"; onActivated: root.addRequested([]); Behavior on opacity { NumberAnimation { duration: Theme.motionFast } } }
    }

    // Desktop: continue across the full grid width, filters on the next row;
    // search is a Back layer. Sorting sits beside search, close to the results.
    Column {
        id: libraryTools
        objectName: "libraryTools"
        x: root.contentX; y: header.height + Theme.s16
        width: root.contentW
        spacing: Theme.s16
        opacity: root.total > 0 ? root.contentOpacity : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.motionMedium } }
        Collapse {
            width: parent.width
            open: !!root.continuing
            LibraryContinue {
                id: continueBook
                width: parent.width
                book: root.continuing || ({})
                onOpenRequested: root.openBook(book, continueBook.transitionCover)
            }
        }
        Item {
            objectName: "libraryFilterRow"
            width: parent.width
            height: Math.max(filters.height, trailing.height) + (stacked ? trailing.height + Theme.s8 : 0)
            readonly property bool stacked: filters.implicitWidth + trailing.width + Theme.s16 > width
            FilterRow {
                id: filters
                objectName: "libraryFilters"
                width: parent.stacked ? parent.width : Math.min(implicitWidth, parent.width - trailing.width - Theme.s16)
                label: S.s_loc_sach_bebccfba
                options: [{value: "all", label: S.s_tat_ca_49c73a31}, {value: "listening", label: S.s_nghe_do_7e529071}, {value: "new", label: S.s_chua_nghe_2fbea4c8}, {value: "finished", label: S.s_nghe_xong_9480636e}, {value: "favorite", label: S.s_heart_favorite}]
                value: root.filter
                onPicked: value => root.filter = value
            }
            Row {
                id: trailing
                x: parent.width - width
                y: parent.stacked ? filters.height + Theme.s8 : 0
                spacing: Theme.s8
                Behavior on y { NumberAnimation { duration: Theme.reduceMotion ? 0 : Theme.motionMedium; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard } }
                Button {
                    id: order; objectName: "librarySort"
                    kind: "ghost"; text: S.s_xep_theo_2b280cd9; icon: "arrow-down-wide-narrow"
                    tip: S.s_xep_theo_0_89631506(root.sortOptions.find(o => o.value === root.sortOrder).label)
                    onActivated: sortMenu.toggle()
                }
                IconButton { id: searchButton; objectName: "librarySearch"; icon: "search"; tip: S.s_tim_sach_1deb0125; onActivated: search.open ? search.close() : search.show() }
            }
        }
        Collapse {
            id: search
            width: parent.width
            function show() { open = true; Nav.openLayer(search); searchField.forceActiveFocus() }
            function close() { if (!open) return; open = false; root.cancelQuery(); root.query = ""; searchField.text = ""; Nav.closedLayer(search); searchButton.forceActiveFocus() }
            Component.onDestruction: Nav.closedLayer(search)
            Row {
                width: parent.width; spacing: Theme.s8
                FormField {
                    id: searchField; objectName: "librarySearchField"
                    width: parent.width - clear.width - Theme.s8
                    label: S.s_tim_sach_1deb0125; placeholderText: S.s_ten_sach_tac_gia_giong_a003bb13
                    Accessible.description: S.s_go_khong_dau_cung_duoc_b7275695
                    text: root.query
                    onTextChanged: if (text !== root.query) root.queueQuery(text)
                    escapeLocal: true; onEscaped: search.close()
                }
                IconButton { id: clear; objectName: "librarySearchClear"; icon: "x"; tip: root.query ? S.s_xoa_o_tim_0bafa7ad : S.s_dong_o_tim_1ba06fdf; onActivated: root.query ? root.query = "" : search.close() }
            }
        }
    }
    Popover {
        id: sortMenu; objectName: "librarySortMenu"; anchorItem: order; panelWidth: 232
        Column {
            id: columnOfChoiceChip
            width: parent.width
            Repeater {
                model: root.sortOptions
                ChoiceChip {
                    required property var modelData
                    fullWidthReason: "Single-column menu (DESIGN 6)"
                    width: columnOfChoiceChip.width; text: modelData.label; selected: root.sortOrder === modelData.value
                    onClicked: { root.sortOrder = modelData.value; Api.store("abook-library-sort", modelData.value); sortMenu.close() }
                }
            }
        }
    }
    Modal {
        id: seriesDialog; objectName: "librarySeries"
        property var group: ({title: "", books: []})
        title: group.title
        panelWidth: 560
        Column {
            id: columnOfButton
            width: parent.width; spacing: Theme.s8
            Repeater {
                model: seriesDialog.group.books
                Button {
                    required property var modelData
                    width: columnOfButton.width; wrap: true; kind: "ghost"; text: modelData.title
                    onActivated: { seriesDialog.close(); root.openBook(modelData, null) }
                }
            }
        }
    }
    function activate(index, sourceItem) {
        const section = shownSections[index]
        if (!section) return
        if (section.books.length > 1) { seriesDialog.group = section; seriesDialog.show() }
        else openBook(section.books[0], sourceItem || null)
    }

    // Kéo file vào thư viện (DropToAdd.tsx): thả một hay nhiều file thì mở "Thêm sách" ở đúng hàng xem trước; đang có hộp khác mở thì nhắc đóng hộp rồi thả lại
    DropArea {
        id: dropArea
        anchors.fill: parent
        z: 5
        onEntered: drag => { drag.accepted = drag.hasUrls }
        onDropped: drop => {
            if (!drop.hasUrls) return
            const paths = drop.urls.map(url => DesktopApi.localPath(url)).filter(path => path !== "")
            if (!paths.length) return
            drop.acceptProposedAction()
            if (Nav.layers.length > 0) Api.notice = S.s_dong_hop_dang_mo_roi_tha_lai_file_nhe_448c0946
            else root.addRequested(paths)
        }
        ImportDrop { anchors.fill: parent; shown: dropArea.containsDrag && Nav.layers.length === 0 }
    }

    // Lưới ảo hoá theo HÀNG: mỗi delegate là một hàng N ô, cao bằng ô cao nhất của hàng (tên dài xuống dòng đủ, không cắt).
    Item {
        id: resultViewport
        anchors.top: libraryTools.bottom; anchors.topMargin: Theme.s16
        anchors.bottom: parent.bottom; width: parent.width
        clip: true
        DragHandler {
            target: null
            xAxis.enabled: true; yAxis.enabled: false
            onActiveChanged: {
                if (active || Math.abs(translation.x) < 48) return
                const filters = root.filterOrder
                root.filter = filters[Math.max(0, Math.min(filters.length - 1, root.filterIndex + (translation.x < 0 ? 1 : -1)))]
            }
        }
        ContentSlide {
            id: resultSlide
            objectName: "libraryResultSlide"
            anchors.fill: parent
            sourceItem: resultViewport
        }
    }
    ListView {
        id: list
        parent: resultViewport
        width: parent.width; height: parent.height
        x: Theme.reduceMotion ? 0 : root.resultDirection * width * (1 - root.resultProgress)
        opacity: root.contentOpacity * (Theme.reduceMotion ? root.resultProgress : 1)
        visible: opacity > 0 && root.count > 0
        focus: true
        clip: true
        model: root.count > 0 ? Math.ceil(root.count / root.cols) : 0
        bottomMargin: Theme.s32
        cacheBuffer: 400
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: false
        reuseItems: true
        Accessible.role: Accessible.List
        Accessible.name: S.s_sach_0c2b3e9b

        delegate: Item {
            id: rowItem
            required property int index
            readonly property int first: index * root.cols
            // Hàng còn trong bể tái dùng (reuseItems) khi màn bị huỷ: ngữ cảnh đã đi, root và ListView.view là null.
            width: ListView.view ? ListView.view.width : 0
            height: cells.childrenRect.height + (root ? root.gap : 0)
            Item {
                id: cells
                readonly property int count: Math.max(0, Math.min(root.cols, root.count - rowItem.first))
                objectName: "libraryGridRow"
                width: root.contentW
                x: root.contentX
                Behavior on x {
                    NumberAnimation {
                        duration: Theme.reduceMotion ? 0 : Theme.motionMedium
                        easing.type: Easing.BezierSpline
                        easing.bezierCurve: Theme.easeStandard
                    }
                }
                Repeater {
                    model: cells.count
                    BookCell {
                        id: cell
                        required property int index
                        readonly property int at: rowItem.first + index
                        readonly property var section: root.shownSections[at] || {title: "", books: [{}]}
                        readonly property var info: section.books[0]
                        x: index * root.cellW
                        Behavior on x {
                            NumberAnimation {
                                duration: Theme.reduceMotion ? 0 : Theme.motionMedium
                                easing.type: Easing.BezierSpline
                                easing.bezierCurve: Theme.easeStandard
                            }
                        }
                        coverWidth: root.coverW
                        title: section.books.length > 1 ? section.title : info.title || ""
                        subtitle: section.books.length > 1 ? section.books.length + S.s_tap_269b0b3d : ""
                        Accessible.name: section.books.length > 1 ? S.s_mo_bo_0_676ecc6b(section.title) : title
                        Accessible.description: section.remote && section.books.length > 1 ? S.s_co_sach_tren_may_khac_3b7cdd88 : ""
                        book: info
                        playVisible: section.books.length === 1
                        onReadRequested: root.readRequested(info)
                        coverKey: info.coverKey || ""
                        progress: info.progress || 0
                        source: section.remote ? (section.books.find(b => b.source) || {}).source || "" : ""
                        remoteSeries: section.books.length > 1 && !!section.remote
                        twin: section.books.length === 1 && !!root.twins[info.bookId]
                        externalFocus: at === root.current && list.activeFocus
                        onClicked: {
                            if (cell.onPlayButton) return
                            root.current = at
                            list.forceActiveFocus(Qt.MouseFocusReason)
                            root.activate(at, cell.transitionCover)
                        }
                    }
                }
            }
        }
        Keys.onReturnPressed: root.activate(root.current)
        Keys.onEnterPressed: root.activate(root.current)
        Keys.onPressed: (event) => {
            const rows = Math.max(1, Math.floor(height / (Theme.coverMax * Theme.coverRatio)) - 1)
            let handled = true
            switch (event.key) {
            case Qt.Key_Left: root.select(root.current - 1); break
            case Qt.Key_Right: root.select(root.current + 1); break
            case Qt.Key_Up: root.select(root.current - root.cols); break
            case Qt.Key_Down: root.select(root.current + root.cols); break
            case Qt.Key_PageUp: root.select(root.current - rows * root.cols); break
            case Qt.Key_PageDown: root.select(root.current + rows * root.cols); break
            case Qt.Key_Home: root.select(0); break
            case Qt.Key_End: root.select(root.count - 1); break
            case Qt.Key_F5: Backend.refreshLibrary(); break
            case Qt.Key_R:
                if (event.modifiers & Qt.ControlModifier) Backend.refreshLibrary()
                else handled = false
                break
            default: handled = false
            }
            event.accepted = handled
        }
        SmoothWheel { flick: list }
        Scrollbar { target: list }
    }
    // DESIGN 5.5: mọi vùng cuộn dọc mờ ở mép còn nội dung, không cắt cứng ngang dòng chữ.
    ScrollEdges { parent: resultViewport; target: list; color: Theme.bg; x: list.x; y: list.y; width: list.width; height: list.height }
    ChapterReader { id: reader }
    onReadRequested: book => reader.begin(book.bookId, -1)

    // Đang tải: khung xám đúng hình nội dung, nhịp mờ 0,6 <-> 1 chu kỳ 1,6 s (DESIGN.md 2). Không vòng xoay.
    Item {
        id: skeleton
        readonly property real skeletonCellH: Math.round(root.coverW * Theme.coverRatio) + 71 + root.gap
        anchors.top: header.bottom
        anchors.topMargin: Theme.s16
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        clip: true
        opacity: root.loading ? 1 : 0
        visible: opacity > 0
        Accessible.role: Accessible.StaticText
        Accessible.name: S.s_dang_mo_abook_90234941
        Behavior on opacity { NumberAnimation { duration: Theme.motionMedium } }
        SequentialAnimation {
            running: skeleton.visible && Nav.uiVisible && !Theme.reduceMotion
            loops: Animation.Infinite
            OpacityAnimator { target: pulse; from: 1; to: Theme.skeletonLow; duration: Theme.skeletonHalf; easing.type: Easing.InOutSine }
            OpacityAnimator { target: pulse; from: Theme.skeletonLow; to: 1; duration: Theme.skeletonHalf; easing.type: Easing.InOutSine }
        }
        // Nhịp mờ trên lớp con: opacity của skeleton là của phần hiện / ẩn (visible bám theo nó), nhịp chạy chung thì vòng binding.
        Item {
            id: pulse
            anchors.fill: parent
            Repeater {
                model: Math.max(0, root.cols * Math.ceil(skeleton.height / skeleton.skeletonCellH))
                Item {
                    required property int index
                    x: root.contentX + (index % root.cols) * root.cellW
                    y: Math.floor(index / root.cols) * skeleton.skeletonCellH
                    width: root.coverW
                    height: skeleton.skeletonCellH
                    Rectangle { width: parent.width; height: Math.round(root.coverW * Theme.coverRatio); radius: Theme.radiusCover; color: Theme.sunken }
                    Rectangle { y: Math.round(root.coverW * Theme.coverRatio) + 14; width: parent.width * 0.85; height: 12; radius: Theme.radiusControl; color: Theme.sunken }
                    Rectangle { y: Math.round(root.coverW * Theme.coverRatio) + 34; width: parent.width * 0.5; height: 10; radius: Theme.radiusControl; color: Theme.sunken }
                }
            }
        }
    }

    // Trống / lỗi: một câu + một nút dẫn tới việc tiếp theo (DESIGN.md 2). Lỗi nói tại chỗ cách sửa, không hộp thoại chặn.
    Column {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 40
        spacing: Theme.s16
        opacity: root.failed || root.libraryError || (!root.loading && root.total === 0) ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.motionMedium } }
        // Thư viện trống (EmptyLibrary của desktop/App.tsx): ô icon tai nghe, một câu + một nút chính "Thêm sách"; các lối khác cùng kiểu chữ-có-icon ở hàng dưới
        Collapse {
            width: parent.width
            open: !root.failed && !root.libraryError
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 56; height: 56; radius: Theme.radiusCover
                color: Theme.accentSoft
                Icon { anchors.centerIn: parent; name: "headphones"; size: 28; color: Theme.accentText }
            }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.failed ? S.s_chua_mo_duoc_abook_4bb307da : (root.libraryError ? S.s_chua_tai_duoc_thu_vien_e20e0f11 : S.s_chua_co_sach_30843cb2)
            color: Theme.text
            font.pixelSize: Theme.sizeSection
            font.weight: Theme.weightMedium
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(root.width - 2 * Theme.margin, 460)
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: root.failed ? Backend.message : (root.libraryError ? Backend.library.error : S.s_them_truyen_hoac_tao_sach_noi_4fff75be)
            color: Theme.text2
            font.pixelSize: Theme.sizeBodySmall
        }
        Collapse {
            width: parent.width; open: root.failed || root.libraryError
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: S.s_thu_lai_c58d068c
                // Hỏi lại thư viện là việc của Backend (C++), không phải yêu cầu Api mà nút tự giữ: chờ theo chính Backend.
                busy: Backend.libraryRefreshing
                onActivated: root.failed ? Backend.restart() : Backend.refreshLibrary()
            }
        }
        Collapse {
            width: parent.width; open: !root.failed && !root.libraryError
            Button {
                objectName: "emptyAdd"
                anchors.horizontalCenter: parent.horizontalCenter
                text: S.s_them_sach_2a9d3708
                icon: "plus"
                size: "lg"
                onActivated: root.addRequested([])
            }
        }
        Collapse {
            width: parent.width
            open: !root.failed && !root.libraryError
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 4
                Button { objectName: "emptyStudio"; text: S.s_tao_sach_noi_ab873c7a; icon: "clapperboard"; kind: "ghost"; onActivated: root.studioRequested() }
                Button { objectName: "emptyOpenFile"; text: root.fileOpening ? S.s_dang_mo_98235c77 : S.s_mo_file_sach_d826dd00; icon: "file-audio"; kind: "ghost"; enabled: !root.fileOpening; onActivated: root.openFileRequested() }
            }
        }
    }

    EmptyState {
        parent: resultViewport
        anchors.top: parent.top; anchors.topMargin: Theme.s16
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(parent.width - 2 * Theme.margin, 560)
        transform: Translate { x: Theme.reduceMotion ? 0 : root.resultDirection * resultViewport.width * (1 - root.resultProgress) }
        opacity: !root.loading && !root.failed && !root.libraryError && root.total > 0 && root.count === 0 ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.motionMedium } }
        icon: "search"
        title: root.query ? S.s_khong_thay_7dda2441 + root.query + "”" : S.s_chua_co_sach_30843cb2
        text: root.query ? S.s_thu_ten_sach_hoac_tac_gia_khac_65849efa : root.filter === "listening" ? S.s_chua_nghe_do_cuon_nao_chon_mot_cuon_de_bat_eac6b96e : root.filter === "finished" ? S.s_chua_co_cuon_nao_nghe_xong_8d430580 : root.filter === "favorite" ? S.s_heart_empty : S.s_cuon_nao_cung_da_duoc_nghe_it_nhat_mot_doa_dfabac48
    }
    Component.onCompleted: { root.shownSections = root.sections; const saved = Api.store("abook-library-sort"); if (root.sortOptions.some(o => o.value === saved)) root.sortOrder = saved; list.forceActiveFocus() }
    onVisibleChanged: if (visible) list.forceActiveFocus()
}
