import "UiStrings.js" as S
import QtQuick
import ABook
import "ScriptLogic.js" as Script
import "CastLogic.js" as Cast
import "StudioLogic.js" as Studio
import "TextWrap.js" as TextWrap

// Tab "Kịch bản" của dự án (ScriptTab.tsx, docs/STUDIO_REVIEW.md mục 3): đọc cả chương như kịch bản - câu nào của ai - và đổi người nói của bất kỳ câu
// thoại hay nội tâm nào. Hộp "Việc cần duyệt" chỉ đưa ra chỗ máy nghi; ở đây người nghe duyệt cả chương. Sửa đi đúng đường của thẻ "Ai nói câu này"
// (POST /speaker -> overrides.json -> dây chuyền áp ở ranh giới chương, câu đã thu thì thu lại); mỗi lần sửa hay xác nhận là một nhãn cho vòng học.
// Thanh chương + chú giải người nói DÍNH ở đầu khung khi cuộn (`flick` = danh sách của trang dự án). Bàn phím như web: ↑ ↓ / j k chọn câu (Shift chọn
// nhiều), phím số gán người theo số rồi sang câu kế, Enter danh sách người, P nghe, R thu lại, E cách đọc, / tìm chữ, Ctrl+Z hoàn tác, Esc bỏ chọn.
Item {
    id: root
    property var store: null
    property var work: null
    property string bookId: ""
    property Flickable flick: null
    property Item overlay: null
    property string pendingNote: work ? work.pendingNote : ""
    // Mở từ nơi khác (thẻ việc, menu chương): chương, câu cần tới, có mở sẵn ô chọn người không
    property var target: null
    property var remembered: null
    signal positionChanged(int chapter, string line)
    property string restoreLine: ""
    property bool restorePick: false
    property bool restoring: true
    property bool initialized: false

    property string filter: "all"
    property string who: ""
    property string findText: ""
    property int findAt: 0
    property int asked: 0
    property var added: []
    property string active: ""
    property var selected: []
    property string anchorLine: ""
    property string menuLine: ""
    property string deliveryLine: ""
    property string openedLine: ""
    property real stick: 0
    property var rowById: ({})
    readonly property bool narrow: width < Theme.widthMedium
    readonly property alias scriptStore: scripts

    ScriptStore {
        id: scripts
        store: root.store
        work: root.work
        bookId: root.bookId
        wanted: root.initialized && root.visible
        chapterId: Script.startChapter(scripts.chapters, root.asked)
    }
    readonly property var chapters: scripts.chapters
    readonly property var script: scripts.data
    readonly property var entry: chapters.find(chapter => chapter.chapterId === scripts.chapterId) || null
    readonly property var shown: script ? Script.visibleLines(script.lines, filter, who || null) : []
    readonly property var speechRows: shown.filter(item => Script.isSpeech(item.line)).map(item => item.line)
    readonly property var activeLine: speechRows.find(line => line.stableId === active) || null
    readonly property var people: Script.people(script, added)
    readonly property int unnamed: script ? Script.said(script.lines, Script.UNNAMED) : 0
    readonly property int doubts: script ? script.lines.filter(line => line.hint).length : entry ? entry.hints : 0
    // Chỗ ô tìm chữ khớp (trong câu đang hiện, theo thứ tự đọc): {stableId: [[đầu, cuối]...]}
    readonly property var matches: {
        const out = {}
        if (!findText.trim()) return out
        for (const item of shown) {
            if (item.context) continue
            const ranges = Script.findRanges(item.line.text, findText)
            if (ranges.length) out[item.line.stableId] = ranges
        }
        return out
    }
    readonly property var matchIds: Object.keys(matches)
    readonly property string nowMatch: matchIds.length ? matchIds[Script.wrapIndex(findAt, matchIds.length)] : ""
    readonly property var openLines: script ? script.lines.filter(line => line.editable && !line.wish && !line.hint) : []
    readonly property int doubtful: script ? script.lines.filter(line => line.editable && !line.wish && line.hint).length : 0
    readonly property var group: speechRows.filter(line => selected.indexOf(line.stableId) >= 0)
    readonly property int recordedInGroup: group.filter(line => line.hasAudio && line.retake !== "pending").length

    implicitHeight: page.height
    height: implicitHeight

    function restorePosition(place) {
        restoring = true
        restoreLine = place && typeof place.line === "string" ? place.line : ""
        restorePick = !!(place && place.pick)
        asked = place && Number(place.chapter) || 0
        openedLine = ""
        Later.call(root, root.openWanted)
    }
    onTargetChanged: if (initialized && target) restorePosition(target)
    Component.onCompleted: { restorePosition(target || remembered); initialized = true }
    onActiveChanged: if (initialized && !restoring && script) positionChanged(script.chapterId, active)
    // Đổi chương thì bỏ chọn, bỏ menu (useEffect theo chapterId)
    Listen {
        target: scripts
        function onChapterIdChanged() {
            root.restoring = true
            root.active = ""; root.menuLine = ""; root.deliveryLine = ""; root.selected = []; root.anchorLine = ""
            speakerPop.close(); deliveryPop.close()
        }
    }
    onNowMatchChanged: if (nowMatch) Later.call(root, function() { root.center(root.rowItem(root.nowMatch)) })
    onFindAtChanged: if (nowMatch) Later.call(root, function() { root.center(root.rowItem(root.nowMatch)) })
    onShownChanged: Later.call(root, root.syncRows)

    // Giữ delegate theo stableId, kể cả câu đang bị lọc. Đổi bộ lọc không tạo lại
    // hàng/chữ; mỗi hàng chỉ mờ + Translate. Column dàn lại tại hai đầu hiệu ứng,
    // không hoạt họa height/y của bố cục qua từng khung.
    ListModel { id: lineModel }
    function syncRows() {
        const next = {}, visible = {}
        for (let i = 0; i < shown.length; ++i) visible[shown[i].line.stableId] = {context: shown[i].context, gap: Script.gapBefore(shown, i, filter)}
        const keys = script ? script.lines.map(line => line.stableId) : []
        for (const line of script ? script.lines : []) {
            const found = visible[line.stableId]
            next[line.stableId] = {line: line, context: found ? found.context : false, gap: found ? found.gap : false, present: !!found}
        }
        for (let i = lineModel.count - 1; i >= 0; --i) if (!next[lineModel.get(i).key]) lineModel.remove(i)
        rowById = next
        for (let i = 0; i < keys.length; ++i) {
            if (i < lineModel.count && lineModel.get(i).key === keys[i]) continue
            let at = i + 1
            while (at < lineModel.count && lineModel.get(at).key !== keys[i]) ++at
            if (at < lineModel.count) lineModel.move(at, i, 1)
            else lineModel.insert(i, {key: keys[i]})
        }
        lines.forceLayout()
        Later.call(root, root.openWanted)
    }

    function go(id) {
        if (!id) return
        who = ""
        findAt = 0
        restoreLine = ""; restorePick = false
        asked = id
    }
    function setWho(value) { who = who === value ? "" : value }
    function setFilter(value) { filter = value }

    // ---- hàng và cuộn ----
    function rowItem(stableId) {
        for (let i = 0; i < rows.count; ++i) {
            const holder = rows.itemAt(i)
            if (holder && holder.row.line.stableId === stableId) return holder.row
        }
        return null
    }
    function topOf(item) { return item.mapToItem(flick.contentItem, 0, 0).y }
    // "vừa đủ thấy" (↑ ↓): tính cả thanh dính ở đầu khung
    function nearest(item) {
        if (!item || !flick) return
        const top = topOf(item), bottom = top + item.height
        const ceiling = flick.contentY + header.height + 8
        if (top < ceiling) flick.contentY = Math.max(flick.originY, top - header.height - 8)
        else if (bottom > flick.contentY + flick.height - 16) flick.contentY = bottom - flick.height + 16
    }
    // Giữa khung (chỗ khớp của ô tìm, câu mở từ thẻ việc): thấy cả câu trước lẫn câu sau
    function center(item) {
        if (!item || !flick) return
        const y = topOf(item) - (flick.height + header.height) / 2 + item.height / 2
        flick.contentY = Math.max(flick.originY, Math.min(flick.contentHeight + flick.originY - flick.height, y))
    }
    function updateStick() {
        if (!flick || !visible) { stick = 0; return }
        const top = root.mapToItem(flick.contentItem, 0, 0).y + headerSlot.y
        stick = Math.max(0, Math.min(flick.contentY - top, page.height - headerSlot.y - header.height))
    }
    Listen {
        target: root.flick
        function onContentYChanged() { root.updateStick() }
        function onHeightChanged() { root.updateStick() }
        function onContentHeightChanged() { if (root.restoring) Later.call(root, root.openWanted) }
    }
    onHeightChanged: { updateStick(); if (restoring) Later.call(root, root.openWanted) }

    function range(from, to) {
        const start = speechRows.findIndex(line => line.stableId === from)
        const end = speechRows.indexOf(to)
        if (start < 0 || end < 0) return [to.stableId]
        const low = Math.min(start, end), high = Math.max(start, end)
        return speechRows.slice(low, high + 1).map(line => line.stableId)
    }
    function focusRow(line, extend) {
        if (!line) return
        if (extend) {
            if (!anchorLine) anchorLine = active || line.stableId
            selected = range(anchorLine, line)
        } else {
            anchorLine = ""
            selected = []
        }
        active = line.stableId
        const item = rowItem(line.stableId)
        if (item) { item.forceActiveFocus(Qt.OtherFocusReason); nearest(item) }
    }
    function activate(line) {
        if (line.stableId !== active) { anchorLine = ""; selected = [] }
        active = line.stableId
    }
    function extend(line) {
        if (!anchorLine) anchorLine = active || line.stableId
        selected = range(anchorLine, line)
        active = line.stableId
    }
    // Menu đóng (chọn xong hay Esc) thì tiêu điểm về lại câu, để ↑ ↓ và phím số làm tiếp từ đó
    property int focusGeneration: 0
    function backTo(stableId) {
        menuLine = ""; deliveryLine = ""
        const mine = ++focusGeneration
        Later.call(root, function() {
            if (mine !== root.focusGeneration || speakerPop.open || deliveryPop.open) return
            const item = root.rowItem(stableId)
            if (item) item.forceActiveFocus(Qt.OtherFocusReason)
        })
    }
    // Câu đang đứng nằm trong nhóm đã chọn thì gán cả nhóm; không thì chỉ câu ấy
    function targets(line) {
        return selected.length > 1 && selected.indexOf(line.stableId) >= 0 ? speechRows.filter(item => selected.indexOf(item.stableId) >= 0) : [line]
    }
    // Câu nói kế sau nhóm (theo mã câu: gán xong thì danh sách là bản mới, đối tượng câu cũ không còn trong đó)
    function nextAfter(many) {
        const last = many[many.length - 1].stableId
        const at = speechRows.findIndex(item => item.stableId === last)
        return at >= 0 && at + 1 < speechRows.length ? speechRows[at + 1].stableId : ""
    }
    function focusId(stableId) {
        const line = speechRows.find(item => item.stableId === stableId)
        if (line) focusRow(line, false)
    }
    function pick(line, person, refocus) {
        if (refocus) { speakerPop.close(); backTo(line.stableId) }
        if (!script || !script.castReady || !line.editable) return
        const many = targets(line)
        const lines = many.filter(item => item.editable && !(item.wish && item.wish.value === person.value))
        if (!lines.length) return
        if (person.value !== Script.UNNAMED && !added.some(item => item.value === person.value)) added = added.concat([person])
        // Chọn trong danh sách (Enter, bấm tên) cũng sang câu kế như phím số
        const after = nextAfter(many)
        scripts.assign(lines, person)
        if (refocus && after) Later.call(root, function() { root.focusId(after) })
    }
    // Thu lại câu đang đứng (hay cả nhóm Shift-chọn): chỉ câu đã thu và chưa xin; không câu nào thì nói vì sao
    function askRetake(line) {
        const many = targets(line)
        const lines = many.filter(item => item.hasAudio && item.retake !== "pending")
        if (!lines.length) { Api.toast(Script.retakeNone(many)); return }
        scripts.retake(lines)
    }
    function openSpeaker(line, anchor) {
        if (!script || !script.castReady || !line.editable) return
        ++focusGeneration
        speakerPop.line = line
        speakerPop.scriptData = root.script
        menuLine = line.stableId
        speakerPop.anchorItem = anchor
        speakerPop.show()
    }
    function openDelivery(line, anchor) {
        if (!script || !script.castReady || line.emotion === null) return
        ++focusGeneration
        deliveryPop.line = line
        deliveryPop.scriptData = root.script
        deliveryLine = line.stableId
        deliveryPop.anchorItem = anchor
        deliveryPop.saved = false
        deliveryPop.show()
    }
    // Câu được mở từ thẻ việc: tới đó một lần (giữa khung) và mở ô chọn người nói (tìm được mọi người trong truyện)
    function openWanted() {
        // Nested incubation can deliver data before this owner's completion.
        // Its initial chapter must not overwrite the parent's saved position.
        if (!initialized || !script) return
        if (restoreLine) {
            const line = script.lines.find(item => item.stableId === restoreLine)
            if (line) {
                const item = rowItem(line.stableId)
                if (!item) return
                // Column và footer ListView polish ở lượt khác. Đợi chiều cao
                // thật trước khi cuộn, nếu không Flickable kẹp về đầu khung cũ.
                if (flick && (height < lines.height || flick.originY + flick.contentHeight < mapToItem(flick.contentItem, 0, height).y - 1)) return
                openedLine = restoreLine
                focusRow(line, false)
                center(item)
                if (restorePick && script.castReady && line.editable) openSpeaker(line, item.speakerChip)
            }
            // Như web: câu đã mất thì giữ chương, không tự chọn câu khác.
            restoreLine = ""; restorePick = false
        }
        restoring = false
        positionChanged(script.chapterId, active)
    }

    function onKey(event) {
        if (menuLine || deliveryLine || scopePop.open || (event.modifiers & (Qt.AltModifier | Qt.ControlModifier | Qt.MetaModifier))) return
        const index = activeLine ? speechRows.indexOf(activeLine) : -1
        const shift = Boolean(event.modifiers & Qt.ShiftModifier)
        const key = event.key
        if (key === Qt.Key_Down || key === Qt.Key_J) {
            focusRow(speechRows[Math.min(index + 1, speechRows.length - 1)], shift)
        } else if (key === Qt.Key_Up || key === Qt.Key_K) {
            focusRow(speechRows[Math.max(index - 1, 0)], shift)
        } else if (key === Qt.Key_Escape && selected.length) {
            anchorLine = ""; selected = []
        } else if (key === Qt.Key_P && !shift && activeLine && activeLine.hasAudio) {
            Clip.toggle("script-" + activeLine.segmentId, store.path("/media/books/" + bookId + "/samples/" + activeLine.segmentId))
        } else if ((key === Qt.Key_Return || key === Qt.Key_Enter || key === Qt.Key_Space) && activeLine) {
            const item = rowItem(activeLine.stableId)
            if (item) openSpeaker(activeLine, item.speakerChip)
        } else if (key === Qt.Key_Slash) {
            findField.forceActiveFocus()
        } else if (key === Qt.Key_R && activeLine) {
            askRetake(activeLine)
        } else if (key === Qt.Key_E && !shift && activeLine && script.castReady && activeLine.emotion !== null) {
            const item = rowItem(activeLine.stableId)
            if (item) openDelivery(activeLine, item.deliveryAnchor)
        } else if (key >= Qt.Key_1 && key <= Qt.Key_9 && activeLine) {
            const person = people[key - Qt.Key_1]
            if (!person) return
            const line = activeLine
            const after = nextAfter(targets(line)) || line.stableId
            pick(line, person, false)
            focusId(after)
        } else return
        event.accepted = true
    }
    Shortcut {
        sequences: [StandardKey.Undo]
        enabled: root.visible && !root.menuLine && !root.deliveryLine && !scopePop.open
        onActivated: scripts.undoLast()
    }

    Column {
        id: page
        width: parent.width
        spacing: 0
        Item { width: 1; height: 20 }
        InlineError {
            objectName: "scriptContentsError"
            width: parent.width
            open: scripts.contents.error !== null && scripts.contents.data === null
            message: S.s_ban_hay_kiem_tra_ket_noi_roi_tai_lai_kich_9c98c8b3
            onRetry: scripts.contents.load()
        }
        EditBookSkeleton {
            Reveal { shown: scripts.contents.loading }
            width: parent.width * 2 / 3
            shape: "rows"
            count: 4
            label: S.s_dang_tai_kich_ban_0eea9c53
        }
        EmptyState {
            id: scriptEmpty
            objectName: "scriptEmpty"
            Reveal { target: scriptEmpty; shown: scripts.contents.data !== null && root.chapters.length === 0 }
            width: parent.width
            height: visible ? implicitHeight + 40 : 0
            icon: "book-open-text"
            title: S.s_chua_co_kich_ban_0692980e
            text: S.s_kich_ban_hien_ra_khi_may_da_phan_tich_xong_6fe414dd
        }
        Column {
            id: main
            Reveal { shown: root.chapters.length > 0 }
            width: parent.width
            spacing: 0
            Text {
                objectName: "scriptIntro"
                width: Math.min(parent.width, 768)
                text: S.s_bam_ten_de_doi_nguoi_noi_dau_vang_la_cau_c_bf16b47d
                color: Theme.text2
                wrapMode: Text.Wrap
                font.pixelSize: Theme.sizeBodySmall
            }
            Collapse {
                objectName: "scriptNoAudio"
                width: Math.min(parent.width, 768)
                open: !!root.script && root.script.lines.length > 0 && !root.script.lines.some(line => line.hasAudio)
                Text {
                    width: parent.width
                    topPadding: 4
                    text: S.s_thu_xong_chuong_se_nghe_lai_duoc_tung_cau_f8926561
                    color: Theme.text2
                    wrapMode: Text.Wrap
                    font.pixelSize: Theme.sizeBodySmall
                }
            }
            // Chỗ của thanh dính (thanh thật nằm trên cùng, trượt theo khung khi cuộn)
            Item { id: headerSlot; width: parent.width; height: header.height }
            InlineError {
                objectName: "scriptChapterError"
                width: parent.width
                open: scripts.script.error !== null && !root.script
                message: S.s_ban_hay_kiem_tra_ket_noi_roi_tai_lai_chuon_a61802ff
                onRetry: scripts.script.load()
            }
            Column {
                objectName: "scriptSkeleton"
                Reveal { shown: !root.script && scripts.script.error === null }
                width: parent.width
                topPadding: 16
                spacing: 8
                Repeater {
                    model: 8
                    delegate: Rectangle { width: parent ? parent.width : 0; height: 36; radius: Theme.radiusControl; color: Theme.hover }
                }
            }
            Column {
                id: chapterBody
                Reveal { shown: !!root.script }
                width: parent.width
                spacing: 0
                Item {
                    objectName: "scriptNotReady"
                    Reveal { shown: !!root.script && !root.script.castReady }
                    width: parent.width
                    height: visible ? notReady.height + 24 : 0
                    Icon { y: 14; name: "clock"; size: 16; color: Theme.text2 }
                    Text {
                        id: notReady
                        x: 24; y: 12
                        width: parent.width - x
                        text: S.s_sua_nguoi_noi_duoc_sau_buoc_phan_vai_ed1cbb3f
                        color: Theme.text
                        wrapMode: Text.Wrap
                        font.pixelSize: Theme.sizeBodySmall
                    }
                }
                // Chương kể ngôi thứ nhất: máy gán nhầm câu của người khác cho "tôi" nhiều nhất - mời soát riêng câu của người kể trước
                Item { id: scriptFirstPerson;
                    objectName: "scriptFirstPerson"
                    readonly property var first: root.script ? root.script.firstPerson : null
                    Reveal { shown: !!root.script && root.script.castReady && !!scriptFirstPerson.first && !!scriptFirstPerson.first.chip && root.who !== scriptFirstPerson.first.chip }
                    width: parent.width
                    height: visible ? firstFlow.height + 12 : 0
                    Flow {
                        id: firstFlow
                        y: 12
                        width: parent.width
                        spacing: 8
                        Text {
                            width: Math.min(implicitWidth, firstFlow.width)
                            height: Math.max(32, implicitHeight)
                            verticalAlignment: Text.AlignVCenter
                            text: S.s_chuong_ke_ngoi_thu_nhat_may_hay_nham_cau_c_b15169be
                            color: Theme.text2
                            wrapMode: Text.Wrap
                            font.pixelSize: 14
                        }
                        Button {
                            objectName: "scriptFirstPersonCheck"
                            size: "sm"
                            kind: "ghost"
                            readonly property var first: parent.parent.first
                            readonly property var person: first && root.script ? root.script.cast.find(item => item.value === first.chip) : null
                            text: first ? S.s_soat_cau_cua_b1475472 + (person ? person.label : first.label) : ""
                            onActivated: root.setWho(first.chip)
                        }
                    }
                }
                // Đang chọn nhiều câu (Shift): một phím số gán cả nhóm; thu lại cả nhóm (chỉ câu đã thu)
                Collapse {
                    objectName: "scriptSelection"
                    width: parent.width
                    open: root.selected.length > 1
                    Item {
                        width: parent.width
                        height: selectionFlow.height + 12
                        Flow {
                            id: selectionFlow
                            x: 12; y: 12
                            width: parent.width - 24
                            spacing: 8
                            Text {
                                height: 32
                                verticalAlignment: Text.AlignVCenter
                                text: S.s_dang_chon_b79eb4ba + root.selected.length + S.s_cau_b07e1008
                                color: Theme.text
                                font.pixelSize: 14
                                font.weight: Theme.weightBold
                            }
                            Text {
                                width: Math.min(implicitWidth, selectionFlow.width)
                                height: Math.max(32, implicitHeight)
                                verticalAlignment: Text.AlignVCenter
                                text: S.s_phim_so_hay_chon_nguoi_o_mot_cau_trong_nho_342b4e5a + root.selected.length + S.s_cau_u00a0_u00a0esc_bo_chon_7b208736
                                color: Theme.text2
                                wrapMode: Text.Wrap
                                font.pixelSize: 14
                            }
                            Button {
                                objectName: "scriptGroupRetake"
                                size: "sm"
                                kind: "ghost"
                                icon: "refresh-cw"
                                enabled: root.recordedInGroup > 0 && !scripts.retaking
                                tip: root.recordedInGroup ? "" : S.s_cac_cau_dang_chon_chua_thu_hay_da_xin_thu_283d1f95
                                text: root.recordedInGroup ? S.s_thu_lai_bceb80c2 + root.recordedInGroup + S.s_cau_b07e1008 : S.s_chua_co_ban_thu_9897618d
                                onActivated: root.askRetake(root.group[0])
                            }
                        }
                    }
                }
                EmptyState {
                    id: scriptNoLines
                    objectName: "scriptNoLines"
                    Reveal { target: scriptNoLines; shown: !!root.script && root.shown.length === 0 }
                    width: parent.width
                    height: visible ? implicitHeight + 40 : 0
                    icon: "book-open-text"
                    title: Script.emptyTitle(root.who, Script.whoLabel(root.people, root.who), root.filter, !!root.script && root.script.lines.length === 0)
                    text: Script.emptyText(root.who, root.filter, !!root.script && root.script.lines.length === 0)
                }
                Column {
                    id: lines
                    objectName: "scriptLines"
                    Reveal { shown: lines.height > lines.topPadding }
                    width: parent.width
                    topPadding: 12
                    Keys.onPressed: event => root.onKey(event)
                    Accessible.role: Accessible.List
                    Accessible.name: root.script ? S.s_kich_ban_f1bc89e3 + root.script.title : ""
                    Repeater {
                        id: rows
                        model: lineModel
                        delegate: Item {
                            id: holder
                            required property string key
                            readonly property var item: root.rowById[key] || ({line: {}, context: false, gap: false, present: false})
                            readonly property bool gap: item.gap
                            readonly property bool present: item.present
                            property real reveal: present ? 1 : 0
                            property bool motionReady: false
                            readonly property bool settled: reveal === (present ? 1 : 0)
                            visible: present || reveal > 0
                            enabled: present
                            opacity: reveal
                            transform: Translate { y: Theme.reduceMotion ? 0 : (holder.present ? 6 : -4) * (1 - holder.reveal) }
                            Behavior on reveal {
                                enabled: holder.motionReady
                                NumberAnimation {
                                    duration: Theme.reduceMotion ? Theme.motionFast : (holder.present ? Theme.motionMedium : Theme.motionMediumOut)
                                    easing.type: Easing.BezierSpline
                                    easing.bezierCurve: holder.present ? Theme.easeDecelerate : Theme.easeAccelerate
                                }
                            }
                            Component.onCompleted: motionReady = true
                            property alias row: scriptRow
                            width: lines.width
                            height: scriptRow.height + (gap ? 8 : 0)
                            ScriptRow {
                                id: scriptRow
                                y: holder.gap ? 8 : 0
                                width: parent.width
                                line: holder.item.line
                                context: holder.item.context
                                script: root.script || ({cast: [], others: [], castReady: false})
                                bookId: root.bookId
                                store: root.store
                                active: line.stableId === root.active
                                selected: root.selected.length > 1 && root.selected.indexOf(line.stableId) >= 0
                                marks: root.matches[line.stableId] || []
                                markNow: line.stableId === root.nowMatch
                                pendingNote: root.pendingNote
                                onActivate: root.activate(line)
                                onExtend: root.extend(line)
                                onScope: scopePop.begin(line)
                                onOpenSpeaker: anchor => root.openSpeaker(line, anchor)
                                onOpenDelivery: anchor => root.openDelivery(line, anchor)
                                onPick: person => root.pick(line, person, true)
                                onRetake: root.askRetake(line)
                                onCancelRetake: scripts.cancelRetake([line])
                                onActiveFocusChanged: if (activeFocus && Script.isSpeech(line) && root.active !== line.stableId) root.activate(line)
                            }
                        }
                    }
                }
                // Chân chương: "Duyệt N câu" (coi người nói của các câu chưa ai quyết là đúng) bên trái, "Chương sau" sát phải (justify-between);
                // không đủ chỗ trên một dòng thì "Chương sau" xuống dòng dưới (flex-wrap)
                Item {
                    id: footer
                    objectName: "scriptFooter"
                    readonly property real natural: Math.max(confirmButton.visible ? confirmButton.width : 0, footerNote.implicitWidth)
                    readonly property bool sameLine: !nextChapter.visible || natural + 12 + nextChapter.width <= width
                    width: parent.width
                    height: 41 + (sameLine ? Math.max(footerLeft.height, nextChapter.visible ? nextChapter.height : 0) : footerLeft.height + 12 + nextChapter.height)
                    Rectangle { y: 24; width: parent.width; height: 1; color: Theme.line }
                    Column {
                        id: footerLeft
                        y: 41 + (footer.sameLine && nextChapter.visible ? Math.max(0, (nextChapter.height - height) / 2) : 0)
                        width: Math.min(footer.natural, footer.width)
                        spacing: 4
                        Button {
                            id: confirmButton
                            objectName: "scriptConfirm"
                            Reveal { shown: !!root.script && root.script.castReady && root.openLines.length > 0 }
                            size: "sm"
                            kind: "ghost"
                            icon: "check"
                            busy: scripts.confirming
                            text: S.s_duyet_9a137351 + root.openLines.length + S.s_cau_b07e1008
                            onActivated: scripts.confirm(root.openLines)
                        }
                        Text {
                            id: footerNote
                            objectName: "scriptFooterNote"
                            width: parent.width
                            text: root.script ? Script.footerNote(root.script, root.openLines.length, root.doubtful) : ""
                            color: Theme.text3
                            wrapMode: Text.Wrap
                            font.pixelSize: Theme.sizeCaption
                        }
                    }
                    Interactive {
                        id: nextChapter
                        objectName: "scriptNextChapter"
                        Reveal { shown: !!root.script && root.script.next !== null }
                        x: footer.sameLine ? footer.width - width : -4
                        y: footer.sameLine ? 41 + Math.max(0, (footerLeft.height - height) / 2) : 41 + footerLeft.height + 12
                        width: nextRow.width + 8
                        height: 40
                        Accessible.role: Accessible.Button
                        Accessible.name: S.s_chuong_sau_17d1bd20
                        onClicked: root.go(root.script.next)
                        Row {
                            id: nextRow
                            x: 4
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 4
                            Text { text: S.s_chuong_sau_17d1bd20; color: nextChapter.hovered ? Theme.text : Theme.text2; font.pixelSize: Theme.sizeBodySmall; font.weight: Theme.weightMedium }
                            Icon { anchors.verticalCenter: parent.verticalCenter; name: "skip-forward"; size: 16; color: nextChapter.hovered ? Theme.text : Theme.text2 }
                        }
                    }
                }
            }
        }
    }

    // ---- thanh dính: chương, tìm chữ, bộ lọc, chú giải người nói, phím tắt ----
    Rectangle {
        id: header
        objectName: "scriptHeader"
        visible: main.visible
        x: -8
        y: main.y + headerSlot.y + root.stick
        z: 2
        width: root.width + 16
        height: headerBox.height + 16
        color: Theme.bg
        TapShield {}      // đầu trang dính đè lên các dòng kịch bản: bấm chỗ trống của nó không trúng dòng bên dưới
        Column {
            id: headerBox
            x: 8; y: 8
            width: root.width
            spacing: 8
            Flow {
                id: toolbar
                width: parent.width
                spacing: 16
                Row {
                    id: chapterNav
                    width: root.narrow ? toolbar.width : implicitWidth
                    spacing: 0
                    Interactive {
                        id: chapterButton
                        objectName: "scriptChapter"
                        x: -10
                        width: Math.min(chapterTitle.implicitWidth + 40, (root.narrow ? toolbar.width : 416) - 80)
                        height: Math.max(36, chapterTitle.height + 12)
                        pressScaling: false
                        Accessible.role: Accessible.ComboBox
                        Accessible.name: S.s_chuong_2d157977
                        onClicked: chapterMenu.toggle()
                        Rectangle { anchors.fill: parent; radius: Theme.radiusControl; color: Theme.hover; opacity: chapterButton.hovered || chapterMenu.open ? 1 : 0 }
                        Text {
                            id: chapterTitle
                            x: 10
                            width: Math.min(implicitWidth, chapterButton.width - 36)
                            anchors.verticalCenter: parent.verticalCenter
                            text: root.entry ? TextWrap.pretty(Script.chapterLabel(root.entry)) : ""
                            color: Theme.text
                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                            font.pixelSize: Theme.sizeBodySmall
                            font.weight: Theme.weightMedium
                        }
                        Icon {
                            x: chapterTitle.x + chapterTitle.width + 6
                            anchors.verticalCenter: parent.verticalCenter
                            name: "chevron-down"
                            size: 16
                            color: Theme.text3
                            rotation: chapterMenu.open ? 180 : 0
                            Behavior on rotation { NumberAnimation { duration: Theme.motionFast } }
                        }
                    }
                    IconButton {
                        objectName: "scriptPrevious"
                        icon: "skip-back"
                        tip: S.s_chuong_truoc_4750f9e9
                        Accessible.name: S.s_chuong_truoc_4750f9e9
                        enabled: !!root.script && !!root.script.previous
                        opacity: enabled ? 1 : 0.4
                        onActivated: root.go(root.script.previous)
                    }
                    IconButton {
                        objectName: "scriptNext"
                        icon: "skip-forward"
                        tip: S.s_chuong_sau_17d1bd20
                        Accessible.name: S.s_chuong_sau_17d1bd20
                        enabled: !!root.script && !!root.script.next
                        opacity: enabled ? 1 : 0.4
                        onActivated: root.go(root.script.next)
                    }
                }
                Text { id: textItem;
                    Reveal { shown: root.narrow && !!root.entry && textItem.text !== "" }
                    width: toolbar.width
                    text: root.entry ? Script.chapterExtras(root.entry) : ""
                    color: Theme.text3
                    wrapMode: Text.Wrap
                    font.pixelSize: Theme.sizeCaption
                }
                Item {
                    width: root.narrow ? toolbar.width : 240
                    height: 36
                    WorkField {
                        id: findField
                        objectName: "scriptFind"
                        width: parent.width
                        y: 2
                        leftPadding: 32
                        rightPadding: findCount.width + 16
                        label: S.s_tim_chu_trong_chuong_nay_75ba2c08
                        placeholderText: S.s_tim_chu_trong_chuong_3a69db97
                        escapeLocal: text !== ""
                        onTextChanged: { root.findText = text; root.findAt = 0 }
                        onEscaped: text = ""
                        Keys.onPressed: event => {
                            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                                root.findAt += (event.modifiers & Qt.ShiftModifier) ? -1 : 1
                                event.accepted = true
                            }
                        }
                    }
                    Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 16; color: Theme.text3 }
                    Text {
                        id: findCount
                        objectName: "scriptFindCount"
                        anchors.right: parent.right
                        anchors.rightMargin: 8
                        anchors.verticalCenter: parent.verticalCenter
                        text: Script.findCount(root.findText, root.findAt, root.matchIds.length)
                        color: Theme.text2
                        font.pixelSize: Theme.sizeCaption
                        Accessible.role: Accessible.StaticText
                    }
                }
                FilterRow {
                    objectName: "scriptFilter"
                    width: Math.min(implicitWidth, parent.width)
                    label: S.s_hien_cau_nao_959e6c6b
                    value: root.filter
                    options: [{value: "all", label: S.s_ca_chuong_46eb4e7a}, {value: "speech", label: S.s_chi_loi_noi_a7c5728f}, {value: "doubt", label: S.s_may_nghi_u00a0_u00a0_c4362d4a + root.doubts}]
                    onPicked: value => root.setFilter(value)
                }
            }
            // Chú giải người nói: bấm để chỉ xem câu của họ, bấm lại để xem tất cả
            Flow {
                objectName: "scriptLegend"
                Reveal { shown: !!root.script && (root.people.length > 0 || root.unnamed > 0) }
                x: -4
                width: parent.width + 4
                spacing: 4
                Accessible.role: Accessible.Grouping
                Accessible.name: S.s_nguoi_noi_trong_chuong_bam_de_chi_xem_cau_b5f0aad7
                Repeater {
                    model: Script.legend(root.people, root.unnamed)
                    delegate: Interactive {
                        id: chip
                        required property var modelData
                        readonly property bool on: root.who === modelData.person.value
                        objectName: "legendChip"
                        width: chipRow.width + 12
                        height: 28
                        opacity: root.who && !on ? 0.5 : 1
                        tip: modelData.person.value === Script.UNNAMED ? S.s_cau_may_chua_biet_ai_noi_va_vai_phu_khong_2bf6e97f : ""
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.person.label
                        Accessible.checked: on
                        onClicked: root.setWho(modelData.person.value)
                        Behavior on opacity { NumberAnimation { duration: Theme.motionFast } }
                        Rectangle { anchors.fill: parent; radius: height / 2; color: Theme.hover; opacity: chip.on || chip.hovered ? 1 : 0 }
                        Row {
                            id: chipRow
                            x: 2
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 8
                            AvatarPortrait {
                                id: badge
                                pixels: 24
                                name: chip.modelData.person.value || ""
                                mark: chip.modelData.badge === "?" ? "?" : ""
                                portrait: chip.modelData.person.avatar || null
                                bookId: root.bookId
                                peer: root.store ? root.store.peer : ""
                            }
                            Text { objectName: "legendName"; anchors.verticalCenter: parent.verticalCenter; text: chip.modelData.person.label; color: Theme.accentText; font.pixelSize: 14; font.weight: Theme.weightMedium }
                            Text { anchors.verticalCenter: parent.verticalCenter; text: Studio.formatNumber(chip.modelData.person.lines); color: Theme.text3; font.pixelSize: 14 }
                        }
                    }
                }
                Interactive {
                    id: showAll
                    objectName: "legendAll"
                    Reveal { shown: root.who !== "" }
                    width: showAllRow.width + 16
                    height: 28
                    Accessible.role: Accessible.Button
                    Accessible.name: S.s_xem_tat_ca_44aeb8cb
                    onClicked: root.setWho(root.who)
                    Rectangle { anchors.fill: parent; radius: height / 2; color: Theme.hover; opacity: showAll.hovered ? 1 : 0 }
                    Row {
                        id: showAllRow
                        x: 8
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 4
                        Icon { anchors.verticalCenter: parent.verticalCenter; name: "x"; size: 12; color: Theme.accentText }
                        Text { text: S.s_xem_tat_ca_44aeb8cb; color: Theme.accentText; font.pixelSize: Theme.sizeCaption; font.weight: Theme.weightMedium }
                    }
                }
            }
            MoreInfo {
                id: scriptKeys
                objectName: "scriptKeys"
                Reveal { target: scriptKeys; shown: !!root.script && root.script.castReady && root.people.length > 0 && root.width >= 720 }
                width: parent.width
                label: S.s_phim_tat_7baaed2f
                Flow {
                    width: parent.width
                    spacing: 4
                    Kbd_ { text: S.s_ban_phim_3b989b39 ; plain: true }
                    LookKbd { text: "↑" }
                    LookKbd { text: "↓" }
                    Kbd_ { text: S.s_chon_cau_13758b49; plain: true }
                    LookKbd { text: "Shift" }
                    Kbd_ { text: S.s_chon_nhieu_u00a0_7d614fad; plain: true }
                    LookKbd { text: "1" }
                    Kbd_ { text: "–"; plain: true }
                    LookKbd { text: String(Math.min(Script.HOTKEYS, root.people.length)) }
                    Kbd_ { text: S.s_gan_nguoi_theo_so_roi_sang_cau_ke_u00a0_fa4d3d49; plain: true }
                    LookKbd { text: "Enter" }
                    Kbd_ { text: S.s_danh_sach_u00a0_59498158; plain: true }
                    LookKbd { text: "P" }
                    Kbd_ { text: S.s_nghe_cau_u00a0_800673e1; plain: true }
                    LookKbd { text: "R" }
                    Kbd_ { text: S.s_thu_lai_cau_u00a0_cdca8671; plain: true }
                    LookKbd { text: "/" }
                    Kbd_ { text: S.s_tim_chu_u00a0_3238c248; plain: true }
                    LookKbd { text: "Ctrl" }
                    Kbd_ { text: "+"; plain: true }
                    LookKbd { text: "Z" }
                    Kbd_ { text: S.s_hoan_tac_ada0d6cc; plain: true }
                }
            }
        }
        // Mép dưới thanh dính là mép cuộn của các câu chui xuống dưới nó (DESIGN 5.5 "mọi vùng cuộn dọc"): câu mờ dần vào nền thanh,
        // không bị cắt cứng ngang dòng. Chỉ hiện khi thanh đang dính (có câu đi dưới nó), như ScrollEdges.
        Rectangle {
            objectName: "scrollFadeTop"
            y: parent.height
            width: parent.width
            height: Theme.s16
            Reveal { shown: root.stick > 0 }
            gradient: Gradient {
                GradientStop { position: 0; color: Theme.bg }
                GradientStop { position: 1; color: Qt.alpha(Theme.bg, 0) }
            }
        }
    }

    ScriptScope {
        id: scopePop
        objectName: "scriptScope"
        script: root.script
        store: root.store
        bookId: root.bookId
        onApply: (lines, person) => scripts.assign(lines, person)
        onRefreshed: data => scripts.script.setData(data)
    }
    // ---- bảng nổi: chọn chương, chọn người nói, cách đọc câu ----
    ScriptChapterMenu {
        id: chapterMenu
        objectName: "scriptChapterMenu"
        parent: root.overlay || root
        anchorItem: chapterButton
        chapters: root.chapters
        chapterId: scripts.chapterId
        narrow: root.narrow
        onChosen: id => root.go(id)
    }
    Popover {
        id: speakerPop
        objectName: "scriptSpeakerPop"
        parent: root.overlay || root
        panelWidth: 288
        pad: Theme.s8
        // Keep the accepted payload through every painted exit frame. G0 cancels
        // exitFinished for an interrupted close, so a reopened owner keeps it.
        property var line: null
        property var scriptData: null
        onExitFinished: { line = null; scriptData = null }
        onOpenChanged: if (!open && root.menuLine) root.backTo(root.menuLine)
        Loader {
            width: parent.width
            objectName: "scriptSpeakerLoader"
            active: speakerPop.contentAlive && !!speakerPop.line
            sourceComponent: ScriptSpeakerMenu {
                objectName: "scriptSpeakerMenu"
                width: parent ? parent.width : 0
                line: speakerPop.line
                script: speakerPop.scriptData
                bookId: root.bookId
                peer: root.store ? root.store.peer : ""
                onPicked: person => root.pick(speakerPop.line, person, true)
            }
        }
    }
    Popover {
        id: deliveryPop
        objectName: "scriptDeliveryPop"
        parent: root.overlay || root
        panelWidth: 340
        pad: Theme.s8
        maxHeight: 640
        property bool saved: false
        property bool dirty: false
        property var line: null
        property var scriptData: null
        onExitFinished: { line = null; scriptData = null; dirty = false }
        // Esc / bấm ra ngoài khi còn lựa chọn chưa lưu: bảng đóng và lựa chọn mất - nói ra thay vì lặng lẽ
        onOpenChanged: if (!open && root.deliveryLine) {
            if (dirty && !saved) Api.toast(S.s_chua_luu_cach_doc_cua_cau_nay_lua_chon_vua_15bde49f)
            dirty = false
            root.backTo(root.deliveryLine)
        }
        Loader {
            width: parent.width
            objectName: "scriptDeliveryLoader"
            active: deliveryPop.contentAlive && !!deliveryPop.line
            sourceComponent: ScriptDelivery {
                objectName: "scriptDelivery"
                width: parent ? parent.width : 0
                line: deliveryPop.line
                script: deliveryPop.scriptData
                work: root.work
                onUnsavedChanged: deliveryPop.dirty = unsaved
                onSave: change => {
                    const line = deliveryPop.line
                    deliveryPop.saved = true
                    deliveryPop.close()
                    scripts.fixLine(line, change)
                }
            }
        }
    }

    component Kbd_: Text {
        property bool plain: false
        height: 24
        verticalAlignment: Text.AlignVCenter
        color: Theme.text2
        font.pixelSize: Theme.sizeCaption
    }
}
