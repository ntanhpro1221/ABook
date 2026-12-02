import "UiStrings.js" as S
import QtQuick
import QtQuick.Dialogs
import ABook
import "ImportQueue.js" as Queue
import "TextWrap.js" as TextWrap

// "Thêm sách từ file…" (listen/AddBook.tsx của bản web): EPUB / DOCX / PDF có chữ / TXT / thư mục TXT / file .abook thành sách trong thư viện. Ba bước trong một
// hộp, đổi bước bằng Collapse (mở khép tại chỗ): chọn -> xem lại chương (và gợi ý của máy) -> thêm. Chọn nhiều file thì thành hàng xem trước, mỗi cuốn qua đúng bước
// xem trước của một file. Chữ của truyện không bao giờ bị sửa. Hàm thuần nằm ở ImportQueue.js; ở đây giữ trạng thái và việc gọi máy chủ.
// Back: Esc / ✕ / bấm ra ngoài là một đường (Modal.keepOpen) - hàng đang thêm thì giữ hộp, đang hỏi "Đóng khi còn sách chưa thêm" thì đóng câu hỏi trước (lớp Back riêng),
// hàng còn > 1 cuốn thì hỏi trước khi bỏ. Đổi tên chương là bước con của ImportChapters (cũng một lớp Back).
Modal {
    id: root
    readonly property bool expanded: Theme.widthClass(width) >= 2 && step === "review"
    property real wideT: expanded ? 1 : 0
    Behavior on wideT {
        NumberAnimation { duration: Theme.reduceMotion ? 0 : Theme.motionMedium; easing.type: Easing.BezierSpline; easing.bezierCurve: Theme.easeStandard }
    }
    panelWidth: expanded ? Math.min(width - 2 * Theme.margin, 1160) : 560
    title: preview && queueName !== "" ? queueName + S.s_u00a0_u00a0them_sach_f6090bce : S.s_them_sach_2a9d3708
    description: queue && !preview ? Queue.summaryText(Queue.summarize(queue))
               : preview ? S.s_xem_lai_chuong_truoc_khi_them_chu_cua_truy_c12c6d5d
               : S.s_epub_docx_pdf_co_chu_txt_thu_muc_txt_hay_f_77950f7f

    // ---- Trạng thái ----
    property var preview: null              // bản xem trước của cuốn đang xem (null = chưa có / đang đọc)
    property var shownPreview: null                // bản xem trước cuối cùng: bước xem trước thu lại vẫn vẽ nội dung cũ tới khi thu xong
    property string path: ""                // file / thư mục của cuốn đang xem
    property string bookTitle: ""
    property string busy: ""                // "" | "reading" | "adding"
    property string problem: ""
    property var queue: null                // hàng nhiều file (null = một file)
    property int currentId: -1
    property string working: ""
    property string leave: ""               // "" | "close" | "again": câu hỏi khi hàng còn sách chưa thêm
    property string shownLeave: ""
    property var skipped: []                // dòng ghi công người nghe chọn bỏ khỏi phần đọc
    property bool split: false
    property var footnotes: Queue.NO_FOOTNOTES
    property var picked: []                 // số thứ tự các hàng chương đang tích
    property var names: ({})                // tên chương đã đổi, theo số thứ tự hàng
    property int generation: 0              // mỗi lượt đọc một số; đóng hộp / chọn lại / lượt mới thì lượt cũ hết hiệu lực
    property var lastRead: null
    property int pickSession: -1
    property Item leaveFocus: null

    signal openBook(string id)
    signal openStudio(string id)

    readonly property var groups: shownPreview ? Queue.groupSuggestions(shownPreview.suggestions || [], shownPreview.chapters, picked) : []
    readonly property var totals: shownPreview ? Queue.pickedTotals(shownPreview.chapters, picked) : ({chapters: 0, words: 0})
    readonly property bool nothingPicked: preview !== null && picked.length === 0
    readonly property int pending: Queue.unfinished(queue)
    readonly property var notes: shownPreview ? shownPreview.notes.slice(0, shownPreview.notes.length - (shownPreview.suggestions ? shownPreview.suggestions.length : 0)) : []
    // Cuốn "đã có trong thư viện" tính theo các chương MẶC ĐỊNH; tích khác đi là bộ chữ khác, cứ thêm - máy sẽ nói nếu hoá ra đã có.
    readonly property var existing: shownPreview && Queue.isDefaultPick(shownPreview.chapters, picked) ? (shownPreview.existing || null) : null
    readonly property var sameSource: !existing && shownPreview ? (shownPreview.sameSource || null) : null
    readonly property var known: existing || sameSource
    readonly property string queueName: queue && currentId >= 0 ? Queue.queueLabel(queue, currentId) : ""
    readonly property int rest: queue && currentId >= 0 ? Queue.waitingAfter(queue, currentId).length : 0
    readonly property string step: preview ? "review" : (queue ? "queue" : "choose")
    readonly property bool canAdd: bookTitle.trim() !== "" && !nothingPicked

    onPreviewChanged: if (preview) shownPreview = preview
    onLeaveChanged: {
        if (leave !== "") {
            shownLeave = leave
            leaveFocus = Window.window ? Window.window.activeFocusItem : null
            Nav.openLayer(leaveLayer)
        } else {
            Nav.closedLayer(leaveLayer)
            const back = leaveFocus
            leaveFocus = null
            if (back && open) Later.call(root, function() { back.forceActiveFocus(Qt.BacktabFocusReason) })
        }
    }
    // Lớp Back của câu hỏi: Back đóng câu hỏi, về hộp
    readonly property QtObject leaveLayer: QtObject { function close() { root.leave = "" } }

    // ---- Lượt đọc ----
    function newSession() { return ++generation }
    // Lỗi đã hiện ngay trong hộp thì không báo thêm lần nữa ở thanh thông báo (Api.call tự đặt Api.notice)
    function send(method, route, body, done) {
        Api.call(method, route, body, function(data, error) {
            if (error && Api.notice === error) Api.notice = ""
            done(data, error)
        })
    }
    function setTitle(value) { bookTitle = value; titleField.text = value }
    function clearPreview() {
        preview = null; path = ""; skipped = []; split = false; footnotes = Queue.NO_FOOTNOTES; picked = []; names = ({})
        setTitle("")
    }
    function reset() {
        generation++
        lastRead = null; busy = ""; problem = ""; queue = null; currentId = -1; working = ""; leave = ""
        typed.text = ""
        clearPreview()
    }
    function clear() { reset() }

    function begin(paths) {
        reset(); show()
        if (paths && paths.length) startPicked(paths.map(Queue.itemFromPath))
        else pickFiles()
    }
    function pickFiles() { pickSession = newSession(); files.open() }
    function pickFolder() { pickSession = newSession(); folder.open() }
    // Vừa chọn / kéo thả xong
    function startPicked(items) {
        if (!items.length) return
        if (items.length === 1) {
            const only = items[0]
            if (only.error !== undefined) problem = only.error
            else if (only.opened) { clear(); dismiss() }
            else read({path: only.path, name: only.name})
            return
        }
        problem = ""
        queue = Queue.buildQueue(items)
        goNext(queue)
    }

    function read(item) {
        lastRead = item
        const mine = newSession()
        problem = ""
        busy = "reading"
        if (Queue.isBookFile(item.path)) {
            openBookPath(item.path, mine, function(ok, error) {
                if (mine !== root.generation) return
                if (error) { root.busy = ""; root.problem = error; return }
                root.clear()
                root.dismiss()
            })
            return
        }
        loadPreview(item, mine, function(error) {
            if (mine !== root.generation) return
            root.busy = ""
            if (error) { root.problem = error; root.path = "" }
        })
    }
    // Đọc file thành bản xem trước: cả truyện trong một file mà máy chắc là nhiều chương thì mở sẵn với "tách" đã tích (bỏ tích được).
    function loadPreview(item, mine, done) {
        path = item.path
        requestPreview(item.path, false, undefined, mine, function(first, error) {
            if (mine !== root.generation) return
            if (error) { done(error); return }
            if (!Queue.splitIsSure(first)) { root.showPreview(first, false); done(""); return }
            root.requestPreview(item.path, true, undefined, mine, function(again, failed) {
                if (mine !== root.generation) return
                root.showPreview(failed ? first : again, !failed)
                done("")
            })
        })
    }
    function requestPreview(file, splitChapters, notes, mine, done) {
        const body = {path: file, splitChapters: splitChapters}
        if (notes) body.footnotes = notes
        send("POST", "/api/listen/import/preview", body, done)
    }
    function showPreview(result, sure) {
        preview = result
        skipped = (result.suggestions || []).filter(row => row.defaultOn).map(row => row.line)
        picked = Queue.defaultPicked(result.chapters)
        names = ({})
        setTitle(result.title || "")
        split = sure
        footnotes = Queue.NO_FOOTNOTES
        titleField.forceActiveFocus(Qt.TabFocusReason)
        titleField.selectAll()
    }
    // Tích / bỏ tích "Tách theo…" hay một đề xuất về chú thích: đọc lại file với lựa chọn mới. Tên sách người dùng đã sửa giữ nguyên; chương đã bỏ tích, tên chương
    // đã đổi và gợi ý đặt lại khi danh sách chương đã khác (còn giữ khi vẫn y như trước - chú thích chỉ đổi chữ trong chương).
    function reread(next) {
        if (!path || !preview) return
        const mine = newSession()
        busy = "reading"
        requestPreview(path, next.split, Queue.footnotesToSend(next.footnotes), mine, function(result, error) {
            if (mine !== root.generation) return
            root.busy = ""
            if (error) { Api.notice = Queue.said(S.s_chua_doc_lai_duoc_file_114c3abe, error); return }
            if (!(root.preview && Queue.sameRows(root.preview.chapters, result.chapters))) {
                root.picked = Queue.defaultPicked(result.chapters); root.names = ({}); root.skipped = []
            }
            root.preview = result
            root.split = next.split
            root.footnotes = next.footnotes
        })
    }

    // ---- Mở file sách .abook / .abookproj như "Mở file sách" ----
    function openBookPath(file, mine, done) {
        send("POST", "/api/listen/open-book-file", {path: file}, function(result, error) {
            if (error) { if (mine === root.generation) done(false, error); return }
            const outcome = Queue.openedOutcome(result)
            if (mine !== root.generation) {
                // Hộp đã đóng: không chuyển trang, nhưng máy đã nhập xong cuốn này - thư viện vẫn phải thấy nó.
                if (outcome.id) DesktopApi.refreshLibrary()
                return
            }
            if (result.how === "older" || result.how === "conflict") {
                recordingReview.begin(result, function(chosen) {
                    if (mine !== root.generation) return
                    if (chosen) root.applyOpened(Queue.openedOutcome(chosen))
                    done(!!chosen, "")
                })
            } else {
                root.applyOpened(outcome)
                done(outcome.ok, "")
            }
        })
    }
    function applyOpened(outcome) {
        if (outcome.named) {
            const named = outcome.named
            Api.notice = Queue.said(named.title, named.note)
            Api.quiet("GET", "/api/listen/books/" + encodeURIComponent(outcome.id), null, function(book, error) {
                if (!error && book && book.title && Api.notice === Queue.said(named.title, named.note))
                    Api.notice = Queue.said(S.s_da_them_c5aaf773 + book.title + "”", named.note)
            })
        } else if (outcome.notice) Api.notice = outcome.notice
        if (!outcome.id) return
        DesktopApi.refreshLibrary()
        if (outcome.studio) openStudio(outcome.id)
        else openBook(outcome.id)
    }
    // "Mở file sách" ở thư viện trống: hộp chọn file của máy chủ, nhập vào thư viện, mở trang sách
    property bool opening: false
    function openFile() {
        if (opening || recordingReview.open) return
        opening = true
        send("POST", "/api/listen/open-book-file", {}, function(result, error) {
            root.opening = false
            if (error) { Api.notice = Queue.said(S.s_chua_mo_duoc_file_sach_2cdc21ae, error); return }
            if (result && (result.how === "older" || result.how === "conflict"))
                recordingReview.begin(result, function(chosen) { if (chosen) root.applyOpened(Queue.openedOutcome(chosen)) })
            else root.applyOpened(Queue.openedOutcome(result))
        })
    }

    Modal {
        id: recordingReview
        objectName: "packageRecordingReview"
        panelWidth: 448
        property var result: null
        property var completed: null
        property bool saving: false
        property string problem: ""
        title: result && result.how === "older" ? S.s_file_nay_cu_hon_ban_dang_co_afc4d520 : S.s_file_nay_co_ban_thu_khac_6036a451
        description: TextWrap.pretty(S.s_chinh_sua_va_cho_nghe_cua_ban_van_duoc_giu_287783a6)
        dismissable: !saving
        keepOpen: function() { return saving }
        function begin(data, done) { result = data; completed = done; saving = false; problem = ""; show() }
        function finish(chosen) {
            const done = completed
            completed = null
            dismiss()
            if (done) done(chosen)
        }
        onClosed: if (completed) finish(null)
        function replace() {
            if (saving || !result || !result.source) return
            saving = true
            root.send("POST", "/api/listen/open-book-file", {path: result.source, allowOlder: true}, function(chosen, error) {
                recordingReview.saving = false
                if (error || (chosen && chosen.error)) { recordingReview.problem = error || chosen.error; return }
                recordingReview.finish(chosen)
            })
        }
        Text { width: parent.width; text: recordingReview.problem; color: Theme.warning; wrapMode: Text.Wrap }
        footer: [EditBookActions {
            width: recordingReview.bodyWidth
            Button {
                objectName: "packageKeep"
                text: S.s_giu_nguyen_1b550a12; kind: "ghost"; enabled: !recordingReview.saving
                onActivated: recordingReview.finish({id: recordingReview.result.id, how: "existing"})
            }
            Button {
                objectName: "packageReplace"
                text: S.s_thay_bang_file_nay_3140e07e; kind: "danger"; busy: recordingReview.saving
                enabled: !!(recordingReview.result && recordingReview.result.source)
                onActivated: recordingReview.replace()
            }
        }]
    }

    // ---- Hàng nhiều file ----
    function openBookFiles(items, mine, done) {
        let current = items, at = 0
        function step() {
            if (mine !== root.generation) return
            while (at < current.length && !(current[at].state === "waiting" && current[at].path !== undefined)) at++
            if (at >= current.length) { done(current); return }
            const item = current[at++]
            root.openBookPath(item.path, mine, function(ok, error) {
                current = error ? Queue.settle(current, item.id, {state: "error", note: error})
                                : Queue.settle(current, item.id, ok === false ? {state: "error", note: S.s_chua_mo_duoc_file_sach_nay_1bc6cc5d} : {state: "opened", note: S.s_da_mo_617b34d1})
                root.queue = current
                step()
            })
        }
        step()
    }
    // Hàng xong: không file nào lỗi thì đóng hộp (một cuốn mới duy nhất thì mở trang sách); có file lỗi thì giữ hộp để đọc lý do.
    function finish(items) {
        const summary = Queue.summarize(items)
        if (summary.failed > 0) { Feedback.play("reject"); return }
        if (summary.added) Feedback.play("confirm")
        const added = items.filter(item => item.state === "added")
        clear()
        dismiss()
        Api.notice = Queue.summaryText(summary)
        if (added.length === 1 && added[0].bookId && summary.opened === 0) openBook(added[0].bookId)
    }
    // Sang cuốn kế trong hàng: file không đọc được ghi lỗi vào hàng và đi tiếp, không chặn các cuốn sau.
    function goNext(start) {
        const mine = newSession()
        clearPreview()
        busy = "reading"
        advance(start, mine)
    }
    function advance(items, mine) {
        if (mine !== generation) return
        const next = Queue.nextWaiting(items)
        if (!next || next.path === undefined) { settleQueue(items, mine); return }
        if (Queue.isBookFile(next.path)) { openBookFiles(items, mine, function(done) { settleQueue(done, mine) }); return }
        currentId = next.id
        queue = items
        loadPreview({path: next.path, name: next.name}, mine, function(error) {
            if (mine !== root.generation) return
            if (error) {
                const rest = Queue.settle(items, next.id, {state: "error", note: error})
                root.queue = rest
                root.advance(rest, mine)
                return
            }
            root.busy = ""
        })
    }
    function settleQueue(items, mine) {
        if (mine !== generation) return
        queue = items
        busy = ""
        finish(items)
    }

    // ---- Thêm ----
    // Thêm cuốn đang xem đúng như người dùng thấy (tên, chương đã tích, gợi ý đã chọn).
    function addCurrent(separate, done) {
        const body = {path: path, title: bookTitle.trim(), separate: Boolean(separate), splitChapters: split,
                      chapters: Queue.chapterPicks(preview.chapters, picked, names)}
        if (preview.sourceFingerprint) body.sourceFingerprint = preview.sourceFingerprint
        const notes = Queue.footnotesToSend(footnotes)
        if (notes) body.footnotes = notes
        const skips = groups.filter(group => skipped.indexOf(group.line) >= 0)
        root.send("POST", "/api/listen/import", body, function(added, error) {
            if (error) { done(null, error); return }
            // Gợi ý người nghe đã chọn: bỏ dòng ấy khỏi phần đọc của cuốn mới (chữ trong sách không đổi). Hỏng thì sách vẫn đã vào thư viện.
            let at = 0
            function next() {
                if (added.how !== "new" || at >= skips.length) { DesktopApi.refreshLibrary(); done(added, ""); return }
                const group = skips[at++]
                root.send("PUT", "/api/books/" + added.id + "/skip", {line: group.line, chapters: group.chapters, skip: true}, function() { next() })
            }
            next()
        })
    }
    function add(separate) {
        if (!preview || busy || !canAdd) return
        busy = "adding"
        const mine = generation
        addCurrent(separate, function(added, error) {
            if (mine !== root.generation) return
            if (error) { root.busy = ""; Feedback.play("reject"); Api.notice = Queue.said(S.s_chua_them_duoc_sach_b327e086, error); return }
            if (root.queue && root.currentId >= 0) {
                // Trong hàng: cuốn này xong, sang cuốn kế (thông báo gộp ở cuối hàng).
                const done = Queue.settle(root.queue, root.currentId, added.how === "existing" ? {state: "existing", note: S.s_da_co_trong_thu_vien_3bb6eeb4, bookId: added.id} : {state: "added", bookId: added.id})
                root.queue = done
                root.goNext(done)
                return
            }
            if (added.how !== "existing") Feedback.play("confirm")
            Api.notice = added.how === "existing" ? S.s_cuon_nay_da_co_trong_thu_vien_2aae08e1 : S.s_da_them_c5aaf773 + root.bookTitle.trim() + "”"
            root.clear()
            root.dismiss()
            root.openBook(added.id)
        })
    }
    // "Thêm phần còn lại": cuốn đang xem thêm đúng như đang hiện, các cuốn sau dùng mặc định của bước xem trước. Cuốn nào lỗi thì ghi vào hàng và đi tiếp.
    function addAll() {
        if (!queue || currentId < 0 || !preview || busy) return
        busy = "adding"
        const mine = generation
        let items = queue.slice()
        // Thư viện xếp cuốn vừa vào lên đầu: thêm từ cuốn CUỐI về cuốn đang xem (cuốn đang xem thêm sau cùng) để cả lô hiện đúng thứ tự đã chọn.
        const order = Queue.waitingAfter(items, currentId).reverse()
        let at = 0
        function ended(result) {
            items = Queue.settle(items, root.currentId, result)
            root.queue = items
            root.openBookFiles(items, mine, function(done) {
                root.busy = ""; root.working = ""
                root.queue = done
                root.clearPreview()
                root.finish(done)
            })
        }
        function mine_() { return mine === root.generation }
        function now() {
            root.working = root.bookTitle.trim()
            if (root.known) { ended({state: "existing", note: root.existing ? S.s_da_co_trong_thu_vien_3bb6eeb4 : S.s_da_them_tu_file_nay_roi_42fe4ad5, bookId: root.known.id}); return }
            root.addCurrent(false, function(added, error) {
                if (!mine_()) return
                ended(error ? {state: "error", note: error}
                            : added.how === "existing" ? {state: "existing", note: S.s_da_co_trong_thu_vien_3bb6eeb4, bookId: added.id} : {state: "added", bookId: added.id})
            })
        }
        function step() {
            if (!mine_()) return
            if (at >= order.length) { now(); return }
            const item = order[at++]
            if (item.path === undefined || Queue.isBookFile(item.path)) { step(); return }
            root.working = item.name
            root.addWithDefaults(item.path, function(result) {
                if (!mine_()) return
                items = Queue.settle(items, item.id, result)
                root.queue = items
                step()
            })
        }
        queue = items
        step()
    }
    // Thêm một cuốn đúng như bước xem trước đề xuất, không hỏi gì: tên của file, các chương mặc định, tách chương khi máy chắc. Cuốn đã có thì không thêm.
    function addWithDefaults(file, done) {
        requestPreview(file, false, undefined, 0, function(first, error) {
            if (error) { done({state: "error", note: error}); return }
            if (!Queue.splitIsSure(first)) { root.addDefaults(file, first, false, done); return }
            root.requestPreview(file, true, undefined, 0, function(again, failed) { root.addDefaults(file, failed ? first : again, !failed, done) })
        })
    }
    function addDefaults(file, result, splitChapters, done) {
        if (result.existing) { done({state: "existing", note: S.s_da_co_trong_thu_vien_3bb6eeb4, bookId: result.existing.id}); return }
        if (result.sameSource) { done({state: "existing", note: S.s_da_them_tu_file_nay_roi_42fe4ad5, bookId: result.sameSource.id}); return }
        const name = (result.title || "").trim()
        if (!name) { done({state: "error", note: S.s_file_nay_chua_co_ten_sach_them_rieng_de_da_ec9e7d95}); return }
        if (Queue.defaultPicked(result.chapters).length === 0) { done({state: "error", note: S.s_file_nay_chua_co_chuong_nao_de_them_83a1704f}); return }
        const body = {path: file, title: name, separate: false, splitChapters: splitChapters}
        if (result.sourceFingerprint) body.sourceFingerprint = result.sourceFingerprint
        send("POST", "/api/listen/import", body, function(added, error) {
            if (error) { done({state: "error", note: error}); return }
            done(added.how === "existing" ? {state: "existing", note: S.s_da_co_trong_thu_vien_3bb6eeb4, bookId: added.id} : {state: "added", bookId: added.id})
        })
    }
    function skipCurrent() {
        if (!queue || currentId < 0) return
        const rest = known ? Queue.settle(queue, currentId, {state: "existing", note: existing ? S.s_da_co_trong_thu_vien_3bb6eeb4 : S.s_da_them_tu_file_nay_roi_42fe4ad5, bookId: known.id})
                           : Queue.settle(queue, currentId, {state: "skipped", note: S.s_bo_qua_c67ba288})
        queue = rest
        goNext(rest)
    }
    // "Chọn lại": còn các cuốn khác trong hàng thì hỏi trước (bỏ cả hàng), không bỏ im lặng
    function chooseAgain() {
        if (pending > 1 && leave !== "again") { leave = "again"; return }
        reset()
    }
    function openExisting(id) {
        reset()
        dismiss()
        openBook(id)
    }
    function openTyped() {
        const typedPath = Queue.cleanPath(typed.text)
        if (typedPath) read({path: typedPath, name: typedPath})
    }

    // A submitted single import can outlive this viewer. A batch keeps its viewer until the remaining books have been submitted.
    keepOpen: function() {
        if (leave !== "") { leave = ""; return true }
        if (busy === "adding" && queue !== null) return true
        if (pending > 1) { leave = "close"; return true }
        generation++
        return false
    }
    // Hộp chỉ là một người xem của lượt thêm sách trên máy chủ (Api.importJobs): đang mở thì hộp tự báo kết quả; đóng giữa chừng thì lượt vẫn chạy,
    // thanh bên hiện tiến độ ngay và thư viện tự làm mới khi lượt xong (Api.pollImports), không nhờ lời gọi lại của hộp đã đóng.
    onOpenChanged: {
        if (open) { Api.importScreens++; return }
        Api.importScreens = Math.max(0, Api.importScreens - 1)
        Api.watchImports()
        generation++; leave = ""; files.close(); folder.close()
    }
    Component.onDestruction: { if (open) Api.importScreens = Math.max(0, Api.importScreens - 1); Nav.closedLayer(leaveLayer) }

    // ---- Chân hộp ----
    footer: [
        ImportActions {
            width: parent ? parent.width : 0
            open: root.leave === "" && ((root.queue !== null && !root.preview && root.busy === "") || root.preview !== null)
            ImportSlot {
                open: root.queue !== null && !root.preview && root.busy === ""
                Button { text: S.s_xong_a6f4543a; onActivated: root.close() }
            }
            ImportSlot {
                open: root.preview !== null
                Button { text: S.s_chon_lai_834274af; kind: "ghost"; enabled: root.busy === ""; onActivated: root.chooseAgain() }
            }
            ImportSlot {
                open: root.preview !== null && root.queue !== null && !root.known
                Button { objectName: "importSkip"; text: S.s_bo_cuon_nay_ba5f36fe; kind: "ghost"; enabled: root.busy === ""; onActivated: root.skipCurrent() }
            }
            ImportSlot {
                open: root.preview !== null && root.rest > 0
                Button { objectName: "importAddRest"; text: S.s_them_phan_con_lai_45b70e44; kind: "ghost"; busy: root.busy === "adding"; enabled: root.canAdd && root.busy === ""; onActivated: root.addAll() }
            }
            ImportSlot {
                open: root.preview !== null && root.known !== null
                Button { objectName: "importAddSeparate"; text: root.existing ? S.s_them_ban_rieng_fe9759e4 : S.s_van_them_ban_moi_f4832361; icon: "copy"; kind: "ghost"; busy: root.busy === "adding"; enabled: root.canAdd && root.busy === ""; onActivated: root.add(true) }
            }
            ImportSlot {
                open: root.preview !== null && root.known !== null && root.queue === null
                Button { objectName: "importOpenKnown"; text: S.s_mo_cuon_do_75ab80a2; icon: "book-open"; enabled: root.busy === ""; onActivated: root.openExisting(root.known.id) }
            }
            ImportSlot {
                open: root.preview !== null && root.known === null
                Button { objectName: "importAdd"; text: S.s_them_vao_thu_vien_cc27dafc; icon: "book-plus"; busy: root.busy === "adding"; enabled: root.canAdd && root.busy !== "reading"; onActivated: root.add(false) }
            }
            ImportSlot {
                open: root.preview !== null && root.queue !== null && root.known !== null
                Button { text: S.s_bo_cuon_nay_ba5f36fe; enabled: root.busy === ""; onActivated: root.skipCurrent() }
            }
        }
    ]

    // ---- Thân hộp ----
    Column {
        width: parent.width
        spacing: 0

        // Hỏi khi hàng còn sách chưa thêm (alertdialog trong hộp): mở khép tại chỗ, có lớp Back riêng
        Collapse {
            id: confirm
            objectName: "importLeave"
            width: parent.width
            open: root.leave !== ""
            Accessible.role: Accessible.AlertMessage
            Accessible.name: root.leave === "again" ? S.s_chon_lai_khi_con_sach_chua_them_4b4c7b1a : S.s_dong_khi_con_sach_chua_them_0406a915
            Column {
                width: parent.width
                topPadding: 16
                bottomPadding: 16 + 16
                spacing: 12
                Text {
                    width: parent.width
                    text: root.shownLeave === "again"
                        ? S.s_con_71d0e2b2 + root.pending + S.s_cuon_chua_them_vao_thu_vien_chon_lai_thi_c_f69d612b
                        : S.s_con_71d0e2b2 + root.pending + S.s_cuon_chua_them_vao_thu_vien_dong_bay_gio_t_4bb486b8
                    color: Theme.text
                    wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                    font.pixelSize: Theme.sizeBodySmall
                    font.weight: Theme.weightMedium
                    textFormat: Text.PlainText
                }
                ImportActions {
                    width: parent.width
                    Button {
                        objectName: "importLeaveDrop"
                        text: root.shownLeave === "again" ? S.s_bo_va_chon_lai_89f7d490 : S.s_bo_phan_con_lai_63a3c314
                        kind: "ghost"
                        onActivated: {
                            if (root.leave === "again") root.chooseAgain()
                            else { root.reset(); root.dismiss() }
                        }
                    }
                    Button { objectName: "importLeaveBack"; text: S.s_quay_lai_them_sach_e5ac9359; onActivated: root.leave = "" }
                }
            }
        }

        // Hàng đã chọn, đang đọc cuốn kế (không có bản xem trước)
        Collapse {
            width: parent.width
            open: root.step === "queue"
            Column {
                width: parent.width
                Collapse {
                    width: parent.width
                    open: root.busy === "reading"
                    ImportSkeleton { width: parent.width; shape: "rows"; count: 1; label: S.s_dang_doc_file_tiep_04269ffc }
                }
                Item {
                    width: parent.width
                    height: queueAfter.implicitHeight + 12
                    ImportQueueList { id: queueAfter; y: 12; width: parent.width; items: root.queue || []; currentId: root.currentId; working: root.working; tall: true }
                }
            }
        }

        // Bước chọn
        Collapse {
            width: parent.width
            open: root.step === "choose"
            Column {
                width: parent.width
                Flow {
                    width: parent.width
                    spacing: 8
                    Button {
                        objectName: "importPickFile"
                        text: root.busy === "reading" ? S.s_dang_doc_1b09d2d9 : S.s_chon_file_sach_1f25282c
                        icon: "file-text"
                        busy: root.busy === "reading"
                        enabled: root.busy === ""
                        onActivated: root.pickFiles()
                    }
                    Button { text: S.s_chon_thu_muc_txt_dd0d140c; icon: "folder"; kind: "ghost"; enabled: root.busy === ""; onActivated: root.pickFolder() }
                }
                Item {
                    width: parent.width
                    height: typed.height + 16
                    FormField {
                        id: typed
                        objectName: "importTyped"
                        y: 16
                        width: parent.width - openTyped.width - 8 + 14
                        label: S.s_duong_dan_file_hay_thu_muc_4a384785
                        placeholderText: S.s_hoac_dan_duong_dan_bb4837f7
                        enabled: root.busy === ""
                        onAccepted: root.openTyped()
                    }
                    Button {
                        id: openTyped
                        y: 16
                        x: parent.width + 14 - width
                        text: S.s_mo_741bd2c2
                        kind: "ghost"
                        enabled: root.busy === "" && Queue.cleanPath(typed.text) !== ""
                        onActivated: root.openTyped()
                    }
                }
                Collapse {
                    width: parent.width
                    open: root.busy === "reading" && root.step === "choose"
                    Item {
                        width: parent.width
                        height: skeleton.implicitHeight + 16
                        ImportSkeleton { id: skeleton; y: 16; width: parent.width; shape: "cards"; count: 2; label: S.s_dang_doc_file_sach_c43ad921 }
                    }
                }
                Item {
                    width: parent.width
                    height: failure.height + (failure.open ? 12 : 0)
                    InlineError { id: failure; y: 12; width: parent.width; message: root.step === "choose" ? root.problem : ""; onRetry: { if (root.lastRead) root.read(root.lastRead); else root.pickFiles() } }
                }
                Text {
                    width: parent.width
                    topPadding: 16
                    text: S.s_pdf_phai_co_chu_pdf_chup_tu_may_quet_thi_a_56803be1
                    color: Theme.text3
                    wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                    font.pixelSize: Theme.sizeCaption
                    textFormat: Text.PlainText
                }
            }
        }

        // Bước xem lại chương
        Collapse {
            id: review
            objectName: "importReview"
            width: parent.width
            open: root.step === "review"
            Item {
                id: reviewLayout
                width: parent.width
                implicitHeight: Math.max(reviewOptions.y + reviewOptions.height, reviewChapters.y + reviewChapters.height)
                height: implicitHeight
                Column {
                    id: reviewMeta
                    objectName: "importDetailsColumn"
                    width: parent.width + (Math.min(360, (parent.width - Theme.s32) / 2) - parent.width) * Math.min(1, root.wideT * 2)
                    Collapse {
                        width: parent.width
                        open: root.queue !== null && root.preview !== null
                        Item {
                            width: parent.width
                            height: queueBefore.implicitHeight + 12 + 16
                            ImportQueueList { id: queueBefore; y: 12; width: parent.width; items: root.queue || []; currentId: root.currentId; working: root.working }
                        }
                    }
                    Text {
                        width: parent.width
                        text: S.s_ten_sach_d54846eb
                        color: Theme.text
                        font.pixelSize: Theme.sizeBodySmall
                        font.weight: Theme.weightMedium
                    }
                    Item {
                        width: parent.width
                        height: titleField.height + 6
                        FormField {
                            id: titleField
                            objectName: "importTitle"
                            y: 6
                            width: parent.width
                            label: S.s_ten_sach_d54846eb
                            placeholderText: S.s_ten_hien_thi_trong_thu_vien_c48c7ac6
                            invalid: root.bookTitle.trim() === ""
                            font.pixelSize: 16
                            font.weight: Theme.weightMedium
                            topPadding: 12
                            bottomPadding: 12
                            leftPadding: 16
                            rightPadding: 16
                            implicitHeight: Math.max(44, contentHeight + 22)
                            background: Rectangle {
                                color: Theme.bg
                                radius: Theme.radiusCover
                                // A two-DIP stroke keeps a fully covered pixel at fractional DPR.
                                border.width: 2
                                border.color: titleField.invalid ? Theme.danger : titleField.activeFocus ? Theme.focus : Theme.controlLine
                                Behavior on border.color { ColorAnimation { duration: Theme.motionFast } }
                            }
                            onTextChanged: root.bookTitle = text
                        }
                    }
                    Collapse {
                        width: parent.width
                        open: root.shownPreview !== null && Boolean(root.shownPreview.author)
                        Text {
                            width: parent.width
                            topPadding: 8
                            text: TextWrap.keepDots(S.s_tac_gia_3fe05994 + (root.shownPreview && root.shownPreview.author ? root.shownPreview.author : ""))
                            color: Theme.text2
                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                            font.pixelSize: Theme.sizeBodySmall
                            textFormat: Text.PlainText
                        }
                    }
                    // Số chương, số chữ + Chọn hết / Bỏ chọn hết
                    Item {
                        id: totalsRow
                        width: parent.width
                        readonly property bool stacked: summaryFlow.implicitWidth + 12 + links.implicitWidth > width
                        height: 16 + (stacked && links.visible ? summaryFlow.height + 4 + links.height : Math.max(summaryFlow.height, links.height))
                        Flow {
                            id: summaryFlow
                            y: 16
                            width: parent.width - (totalsRow.stacked ? 0 : links.implicitWidth + 12)
                            spacing: 4
                            Text {
                                objectName: "importTotals"
                                text: root.totals.chapters + (shownPreview && root.totals.chapters !== root.shownPreview.chapters.length ? " / " + root.shownPreview.chapters.length : "") + S.s_chuong_9e6a01dc
                                color: Theme.text
                                font.pixelSize: Theme.sizeBodySmall
                                font.weight: Theme.weightMedium
                            }
                            FlowDetail {
                                detail: Queue.formatNumber(root.totals.words) + S.s_chu_6117d040
                            }
                        }
                        Row {
                            id: links
                            readonly property real implicitWidth: childrenRect.width
                            Reveal { shown: root.shownPreview !== null && root.shownPreview.chapters.length > 1 }
                            x: totalsRow.stacked ? 0 : parent.width - width
                            y: totalsRow.stacked ? 16 + summaryFlow.height + 4 : 16
                            spacing: 12
                            Repeater {
                                model: [{label: S.s_chon_het_9e8a7c2c, all: true}, {label: S.s_bo_chon_het_669fa50d, all: false}]
                                Interactive {
                                    id: link
                                    required property var modelData
                                    objectName: modelData.all ? "importSelectAll" : "importSelectNone"
                                    width: Math.max(32, linkText.implicitWidth)
                                    height: Math.max(32, linkText.implicitHeight)
                                    enabled: root.busy === ""
                                    opacity: enabled ? 1 : 0.5
                                    ringMargin: 2
                                    Accessible.role: Accessible.Button
                                    Accessible.name: modelData.label
                                    onClicked: root.picked = modelData.all ? root.shownPreview.chapters.map(c => c.index) : []
                                    Text {
                                        id: linkText
                                        anchors.centerIn: parent
                                        text: link.modelData.label
                                        color: Theme.accentText
                                        font.pixelSize: Theme.sizeCaption
                                        font.underline: link.hovered
                                    }
                                }
                            }
                        }
                    }
                    // Tách theo các dòng “Chương N” (file TXT cả truyện)
                    Collapse {
                        width: parent.width
                        open: root.shownPreview !== null && Boolean(root.shownPreview.splitOffer)
                        Item {
                            width: parent.width
                            height: splitCheck.height + 12
                            ImportCheck {
                                id: splitCheck
                                objectName: "importSplit"
                                y: 12
                                width: parent.width
                                label: root.shownPreview && root.shownPreview.splitOffer ? Queue.splitLabel(root.shownPreview) : ""
                                help: root.split ? S.s_moi_dong_chuong_n_mo_mot_chuong_moi_chu_cu_f6621815
                                                 : S.s_ca_truyen_dang_la_mot_chuong_tich_de_tach_96e81c27
                                checked: root.split
                                enabled: root.busy === ""
                                onToggled: value => root.reread({split: value, footnotes: root.footnotes})
                            }
                        }
                    }

                    Collapse {
                        width: parent.width
                        open: root.nothingPicked
                        Text {
                            objectName: "importNothingPicked"
                            width: parent.width
                            topPadding: 8
                            text: S.s_chua_chon_chuong_nao_tich_it_nhat_mot_chuo_416cb9ec
                            color: Theme.danger
                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                            font.pixelSize: Theme.sizeBodySmall
                            textFormat: Text.PlainText
                        }
                    }
                }
                Column {
                    id: reviewOptions
                    objectName: "importOptionsColumn"
                    width: reviewMeta.width
                    y: reviewMeta.height + (reviewChapters.height + Theme.s16) * (1 - Math.max(0, root.wideT * 2 - 1))
                    // Định dạng: ghi chú máy đã đổi định dạng
                    Collapse {
                        width: parent.width
                        open: root.notes.length > 0
                        Item {
                            width: parent.width
                            height: formatFold.height + 12
                            ImportFold {
                                id: formatFold
                                objectName: "importFormat"
                                y: 12
                                width: parent.width
                                storageKey: "format"
                                title: S.s_dinh_dang_36b746b6
                                summary: root.notes.length + S.s_ghi_chu_305e0316
                                Column {
                                    id: columnOfText
                                    width: parent.width
                                    leftPadding: 12
                                    rightPadding: 12
                                    bottomPadding: 12
                                    spacing: 4
                                    Text {
                                        width: parent.width - 24
                                        text: S.s_may_da_doi_dinh_dang_chu_cua_truyen_giu_ng_bdfa175d
                                        color: Theme.text
                                        wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                        font.pixelSize: Theme.sizeCaption
                                        font.weight: Theme.weightMedium
                                        textFormat: Text.PlainText
                                    }
                                    Repeater {
                                        model: root.notes.slice(0, 6)
                                        Text {
                                            required property string modelData
                                            width: columnOfText.width - 24
                                            text: modelData
                                            color: Theme.text2
                                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                            font.pixelSize: Theme.sizeCaption
                                            textFormat: Text.PlainText
                                        }
                                    }
                                    Text {
                                        width: parent.width - 24
                                        Reveal { shown: root.notes.length > 6 }
                                        text: S.s_va_6e638075 + (root.notes.length - 6) + S.s_ghi_chu_nua_fe5122f7
                                        color: Theme.text2
                                        font.pixelSize: Theme.sizeCaption
                                    }
                                }
                            }
                        }
                    }
                    // Chú thích: đề xuất về chú thích trong sách (EPUB / DOCX)
                    Collapse {
                        width: parent.width
                        open: root.shownPreview !== null && Boolean(root.shownPreview.footnotes)
                        Item {
                            width: parent.width
                            height: noteFold.height + 12
                            ImportFold {
                                id: noteFold
                                objectName: "importFootnotes"
                                y: 12
                                width: parent.width
                                storageKey: "footnotes"
                                title: S.s_chu_thich_fc0aa279
                                Column {
                                    id: noteBody
                                    width: parent.width
                                    readonly property var offer: root.shownPreview && root.shownPreview.footnotes ? root.shownPreview.footnotes : ({found: 0, marks: 0, examples: []})
                                    readonly property var said: Queue.footnoteSummary(offer)
                                    leftPadding: 12
                                    rightPadding: 12
                                    bottomPadding: 12
                                    Column {
                                        width: parent.width - 24
                                        topPadding: 12
                                        spacing: 4
                                        Text {
                                            width: parent.width
                                            text: TextWrap.keepDots(noteBody.said.title + S.s_abook_khong_tu_bo_hay_sua_chu_cua_truyen_1318242a)
                                            color: Theme.text
                                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                            font.pixelSize: Theme.sizeCaption
                                            font.weight: Theme.weightMedium
                                            textFormat: Text.PlainText
                                        }
                                        Text { id: textItem;
                                            width: parent.width
                                            Reveal { shown: textItem.text !== "" }
                                            text: noteBody.said.example
                                            color: Theme.text2
                                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                            font.pixelSize: Theme.sizeCaption
                                            textFormat: Text.PlainText
                                        }
                                    }
                                    Collapse {
                                        width: parent.width - 24
                                        open: noteBody.offer.marks > 0
                                        ImportCheck {
                                            width: parent.width
                                            label: S.s_bo_so_goi_b8d25593
                                            help: S.s_0_so_goi_trong_chu_bo_cac_con_so_nhu_2_hay_10ac572b(noteBody.offer.marks)
                                            checked: root.footnotes.hideMarks
                                            enabled: root.busy === ""
                                            onToggled: value => root.reread({split: root.split, footnotes: {hideMarks: value, notes: root.footnotes.notes}})
                                        }
                                    }
                                    // Lời chú: MỘT giá trị (giữ nguyên / cuối chương / bỏ) - hàng chọn-một như web FootnoteChoices và Android NoteMode.
                                    Text {
                                        width: parent.width - 24
                                        topPadding: 8
                                        text: S.s_loi_chu_eca33b1a
                                        color: Theme.text
                                        font.pixelSize: Theme.sizeBodySmall
                                        font.weight: Theme.weightMedium
                                        textFormat: Text.PlainText
                                    }
                                    ChoiceRow {
                                        objectName: "footnoteNotes"
                                        width: parent.width - 24
                                        label: S.s_loi_chu_eca33b1a
                                        enabled: root.busy === ""
                                        value: root.footnotes.notes
                                        options: [{value: "", label: S.s_giu_nguyen_1b550a12}, {value: "end", label: S.s_cuoi_chuong_8e067450}, {value: "drop", label: S.s_bo_loi_chu_b3d90294}]
                                        onPicked: value => root.reread({split: root.split, footnotes: {hideMarks: root.footnotes.hideMarks, notes: value}})
                                    }
                                    Text {
                                        width: parent.width - 24
                                        topPadding: 4
                                        text: S.s_ban_chon_giu_nguyen_de_giu_loi_chu_nhu_tro_fa013ff9
                                        color: Theme.text2
                                        wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                        font.pixelSize: Theme.sizeCaption
                                        textFormat: Text.PlainText
                                    }
                                }
                            }
                        }
                    }
                    // Gợi ý phần đọc: dòng ghi công người nghe có thể bỏ khỏi phần đọc
                    Collapse {
                        width: parent.width
                        open: root.groups.length > 0
                        Item {
                            width: parent.width
                            height: hintFold.height + 12
                            ImportFold {
                                id: hintFold
                                objectName: "importSuggestions"
                                y: 12
                                width: parent.width
                                storageKey: "suggestions"
                                title: S.s_goi_y_phan_doc_b268d95e
                                summary: root.groups.length + S.s_nhom_44c769d6
                                Column {
                                    width: parent.width
                                    leftPadding: 12
                                    rightPadding: 12
                                    bottomPadding: 12
                                    Text {
                                        width: parent.width - 24
                                        topPadding: 4
                                        text: S.s_dong_bo_chi_bi_bo_qua_khi_doc_chu_cua_sach_5cc5fc5e
                                        color: Theme.text2
                                        wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                        font.pixelSize: Theme.sizeCaption
                                        textFormat: Text.PlainText
                                    }
                                    Item {
                                        width: parent.width - 24
                                        height: 8 + hintList.height
                                        Flickable {
                                            id: hintList
                                            y: 8
                                            width: parent.width
                                            height: Math.min(160, hintColumn.height)
                                            contentWidth: width
                                            contentHeight: hintColumn.height
                                            clip: true
                                            boundsBehavior: Flickable.StopAtBounds
                                            Column {
                                                id: hintColumn
                                                width: hintList.width
                                                Repeater {
                                                    model: root.groups
                                                    ImportCheck {
                                                        required property var modelData
                                                        width: hintColumn.width
                                                        inView: y + 11 >= hintList.contentY && y + 31 <= hintList.contentY + hintList.height
                                                        label: S.s_bo_doc_dong_3e82a7fd
                                                        help: "“" + modelData.line + "” - " + Queue.where(modelData.chapters)
                                                        checked: root.skipped.indexOf(modelData.line) >= 0
                                                        enabled: root.busy === ""
                                                        onToggled: value => root.skipped = value ? root.skipped.concat([modelData.line]) : root.skipped.filter(line => line !== modelData.line)
                                                    }
                                                }
                                            }
                                            SmoothWheel { flick: hintList }
                                        }
                                        ScrollEdges { target: hintList; color: Theme.panel; x: hintList.x; y: hintList.y; width: hintList.width; height: hintList.height }
                                        Scrollbar { target: hintList }
                                    }
                                }
                            }
                        }
                    }
                    // Cuốn đã có trong thư viện
                    Collapse {
                        width: parent.width
                        open: root.known !== null
                        Text {
                            objectName: "importKnown"
                            width: parent.width
                            topPadding: 12 + 12
                            bottomPadding: 12
                            text: TextWrap.keepDots(root.existing ? S.s_cuon_nay_da_co_trong_thu_vien_1d0cdfca + root.existing.title + "”."
                                : root.sameSource ? S.s_ban_da_them_file_nay_thanh_cfc38264 + root.sameSource.title + "” (" + root.sameSource.chapters + S.s_chuong_7aae2c68 : "")
                            color: Theme.text2
                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                            font.pixelSize: Theme.sizeBodySmall
                            textFormat: Text.PlainText
                        }
                    }
                    // Đang thêm cả lô
                    Collapse {
                        width: parent.width
                        open: root.busy === "adding" && root.working !== "" && root.queue !== null
                        Item {
                            width: parent.width
                            height: adding.implicitHeight + 12
                            ImportSkeleton { id: adding; y: 12; width: parent.width; shape: "rows"; count: 1; label: S.s_dang_them_b24da066 + root.working }
                        }
                    }
                }
                Item {
                    id: reviewChapters
                    objectName: "importChapterColumn"
                    x: (reviewMeta.width + Theme.s32) * Math.min(1, root.wideT * 2)
                    y: (reviewMeta.height + Theme.s16) * (1 - Math.max(0, root.wideT * 2 - 1))
                    width: parent.width - x
                    height: chapterList.height + 8
                    ImportChapters {
                        id: chapterList
                        x: 0
                        y: 8
                        width: parent.width
                        chapters: root.shownPreview ? root.shownPreview.chapters : []
                        picked: root.picked
                        names: root.names
                        locked: root.busy !== ""
                        onPick: (index, on) => root.picked = on ? root.picked.concat([index]) : root.picked.filter(n => n !== index)
                        onRename: (chapter, value) => root.names = Queue.renameChapter(root.names, chapter, value)
                    }
                }
            }
        }
    }

    FileDialog {
        id: files
        title: S.s_chon_file_sach_1f25282c
        fileMode: FileDialog.OpenFiles
        nameFilters: [S.s_sach_epub_docx_pdf_txt_abook_abookproj_79f2a402, S.s_tat_ca_file_05ec85ad]
        onAccepted: {
            if (root.pickSession !== root.generation || !root.open) return
            root.startPicked(selectedFiles.map(file => Queue.itemFromPath(DesktopApi.localPath(file))))
        }
    }
    FolderDialog {
        id: folder
        title: S.s_chon_thu_muc_txt_dd0d140c
        onAccepted: {
            if (root.pickSession !== root.generation || !root.open) return
            const picked = DesktopApi.localPath(selectedFolder)
            root.read({path: picked, name: Queue.fileName(picked)})
        }
    }
}
