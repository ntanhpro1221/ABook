import "UiStrings.js" as S
import QtQuick
import ABook
import "DevicesLogic.js" as Logic
import "TextWrap.js" as TextWrap

// Khối "Máy tính khác" của Cài đặt › Thiết bị (desktop/OtherComputers.tsx, webui/remote_books.py): ghép bằng địa chỉ + mã 6 số đang hiện
// trên máy kia - đúng mã điện thoại dùng - rồi thư viện của máy ấy hiện trong Thư viện của máy này ("Trên <máy>"). Không chung Wi-Fi thì
// đi Bluetooth (địa chỉ Bluetooth của điện thoại, chọn từ thiết bị đã ghép ở Windows, hay đường Bluetooth dự phòng của máy đã ghép Wi-Fi).
// Máy chủ: GET/POST /api/computers, POST /api/computers/refresh, GET /api/computers/discover, GET /api/computers/bluetooth,
// POST /api/computers/<id>/bluetooth và /stop-waiting, GET /api/computers/<id>/unsent, DELETE /api/computers/<id>[?edits=send|discard].
// Hỏi lại 2 giây một lần khi có máy đang chờ dậy.
Column {
    id: root
    UiActivity { target: root; id: activity; onResumed: { root.now = Date.now() / 1000; root.load(); root.loadBluetooth() } }
    property var view: null                // {name, computers, broken}
    property var libraryBooks: []
    property string booksProblem: ""
    property bool loadFailed: false
    property var bluetoothDevices: []
    property string address: ""
    property string code: ""
    property var confirmation: null
    onAddressChanged: confirmation = null
    onCodeChanged: confirmation = null
    property string pairError: ""
    property bool pairBusy: false
    property bool discovering: false
    property var found: null               // kết quả "Tự tìm": null = chưa tìm
    property bool refreshBusy: false
    property bool bluetoothBusy: false
    property real now: Date.now() / 1000
    property string wasWaking: ""
    // unpair (useUnpair): máy đang hỏi, lựa chọn đang chạy, lỗi lần gửi trước
    property var asking: null              // {computer, unsent}
    property string busyChoice: ""
    property string unpairError: ""
    readonly property var computers: view ? view.computers || [] : []
    readonly property string waking: computers.filter(computer => computer.waking).map(computer => computer.id).join(",")
    readonly property string syncLabel: S.s_ket_noi_wi_fi_7680d1aa
    readonly property var pairedAddresses: computers.filter(computer => Logic.isBluetoothHost(computer.host)).map(computer => Logic.bluetoothAddress(computer))
    readonly property var unpairedDevices: bluetoothDevices.filter(device => (device.services || []).indexOf("release") >= 0 && pairedAddresses.indexOf(String(device.address).toUpperCase()) < 0)
    readonly property var unpairedDevDevices: bluetoothDevices.filter(device => (device.services || []).indexOf("dev") >= 0 && pairedAddresses.indexOf((device.address + "@dev").toUpperCase()) < 0)
    readonly property bool canPair: address.trim() !== "" && /^[0-9]{6}([0-9a-f]{64})?$/i.test(code.replace(/[\s-]/g, ""))
    signal openStudio(string id)

    function say(text) { Api.notice = text }
    function quiet(method, path, body, done) {
        const before = Api.notice
        Api.call(method, path, body, function(result, error) { if (error) Api.notice = before; done(result, error) })
    }
    function done(result) {
        root.view = result
        computerRows.update(result.computers || [])
        DesktopApi.refreshLibrary()
        root.loadBooks()
    }
    function load() {
        quiet("GET", "/api/computers", null, function(view, error) {
            if (error) { if (!root.view) root.loadFailed = true; return }
            root.loadFailed = false
            root.view = view
            computerRows.update(view.computers || [])
            root.loadBooks()
        })
    }
    function loadBooks() {
        quiet("GET", "/api/listen/library", null, function(reply, error) {
            if (error || !Array.isArray(reply)) { root.booksProblem = error || S.s_chua_lam_duoc_luc_nay_2e7cacde; return }
            root.booksProblem = ""
            root.libraryBooks = reply
        })
    }
    function loadBluetooth() {
        // Thiết bị đã ghép ở Windows và dịch vụ ABook qua SDP; lỗi hay rỗng thì thôi, không chặn gì.
        quiet("GET", "/api/computers/bluetooth", null, function(result, error) { if (!error) root.bluetoothDevices = result.devices || [] })
    }
    function pair(fingerprint) {
        pairBusy = true
        pairError = ""
        const known = computers.map(computer => computer.id)
        const target = address
        const entered = code
        Api.quiet("POST", "/api/computers", {address: address, code: code, fingerprint: fingerprint || ""}, function(view, error, detail) {
            root.pairBusy = false
            if (target !== root.address || entered !== root.code) return
            if (error && detail && detail.confirm) { root.confirmation = detail.confirm; return }
            root.confirmation = null
            if (error) { root.pairError = error; root.say(S.s_chua_ghep_duoc_e27b68c8); return }
            // Máy vừa ghép = máy có trong danh sách mới mà danh sách cũ chưa có: nói tên thật (soát UX a11).
            const added = (view.computers || []).find(computer => known.indexOf(computer.id) < 0)
            root.done(view)
            addressField.clear()
            codeField.clear()
            root.say(added && added.name ? S.s_da_ghep_7b3601f2 + added.name : S.s_da_ghep_2bd0972f)
        })
    }
    function refresh() {
        refreshBusy = true
        Api.call("POST", "/api/computers/refresh", null, function(view, error) { root.refreshBusy = false; if (!error) root.done(view) })
    }
    function stopWaiting(id) {
        refreshBusy = true
        Api.call("POST", "/api/computers/" + id + "/stop-waiting", null, function(view, error) { root.refreshBusy = false; if (!error) root.done(view) })
    }
    function setBluetooth(id, bluetoothAddress) {
        bluetoothBusy = true
        Api.call("POST", "/api/computers/" + id + "/bluetooth", {address: bluetoothAddress}, function(view, error) {
            root.bluetoothBusy = false
            if (error) { root.say(S.s_chua_chon_duoc_078e7435); return }
            root.done(view)
            root.say(bluetoothAddress ? S.s_da_chon_bluetooth_du_phong_4a0a6048 : S.s_khong_dung_bluetooth_du_phong_nua_0283e9c4)
        })
    }
    function discover() {
        discovering = true
        Api.call("GET", "/api/computers/discover", null, function(result, error) {
            root.discovering = false
            if (error) { root.say(S.s_chua_tim_duoc_9359cd73); return }
            root.found = result.found || []
        })
    }
    function choose(target) {
        addressField.text = target
        codeField.forceActiveFocus()
    }
    // ---- Bỏ ghép: có gì để mất thì hỏi trước, nói rõ mất gì và giữ gì (shared/useUnpair.tsx) ----
    function reachable(computer) {
        const current = computers.find(item => item.id === computer.id) || computer
        return !current.error && !current.waking
    }
    function runUnpair(computer, choice, finish) {
        const edits = choice === null ? "" : "?edits=" + choice
        const before = Api.notice
        Api.call("DELETE", "/api/computers/" + computer.id + edits, null, function(view, error) {
            if (!error) root.done(view)
            else Api.notice = before
            finish(error)
        })
    }
    function startUnpair(computer) {
        Api.call("GET", "/api/computers/" + computer.id + "/unsent", null, function(unsent, error) {
            if (error) { root.say(S.s_chua_bo_ghep_duoc_7e3c5ca4); return }
            if (Logic.unpairCopy(computer.name, S.s_may_tinh_8eafc226, unsent, root.reachable(computer)) === null) {
                root.runUnpair(computer, null, function(problem) { root.say(problem ? S.s_chua_bo_ghep_duoc_7e3c5ca4 : Logic.unpairDone(computer.name)) })
                return
            }
            root.unpairError = ""
            root.asking = {computer: computer, unsent: unsent}
            unpairDialog.show()
        })
    }
    function chooseUnpair(choice) {
        if (!asking) return
        const target = asking.computer
        busyChoice = choice
        unpairError = ""
        runUnpair(target, choice, function(problem) {
            root.busyChoice = ""
            if (problem) { root.unpairError = problem; return }
            root.say(Logic.unpairDone(target.name))
            unpairDialog.dismiss()
        })
    }

    Component.onCompleted: { load(); loadBluetooth() }
    // Đang chờ một máy dậy: xem lại thường xuyên để thấy nó trả lời (hay hết hạn chờ).
    Timer { interval: 1000; running: activity.running && root.visible && (root.waking !== "" || root.refreshBusy); repeat: true; onTriggered: { root.now = Date.now() / 1000; root.load() } }
    Timer { interval: 30000; running: activity.running && root.visible; repeat: true; onTriggered: root.now = Date.now() / 1000 }
    // Một máy vừa thôi "đang ngủ" (đã trả lời, hay hết hạn): sách của nó có thể vừa hiện ra.
    onWakingChanged: { if (wasWaking !== "" && wasWaking !== waking) DesktopApi.refreshLibrary(); wasWaking = waking }

    DevicesRows { id: computerRows }

    // ---- Khung chờ / lỗi ----
    Collapse {
        width: parent.width
        open: root.view === null && !root.loadFailed
        DevicesSkeleton { width: parent.width; count: 2; label: S.s_dang_tai_thiet_bi_09ddbf1d }
    }
    InlineError {
        width: parent.width
        open: root.view === null && root.loadFailed
        message: S.s_ban_hay_kiem_tra_ket_noi_roi_tai_lai_thiet_cedab5c7
        onRetry: { root.loadFailed = false; root.load() }
    }
    Collapse {
        width: parent.width
        open: root.view !== null
        Column {
            width: parent.width
            // Danh sách máy đã ghép bị hỏng và đã làm lại: một dòng cho người dùng (máy chủ giữ bản hỏng).
            Collapse {
                width: parent.width
                open: Boolean(root.view && root.view.broken)
                Item {
                    width: parent.width
                    implicitHeight: brokenText.height + 16
                    height: implicitHeight
                    Text { id: brokenText; width: parent.width; text: root.view && root.view.broken ? root.view.broken : ""; color: Theme.warning; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; font.pixelSize: Theme.sizeBodySmall }
                }
            }
            // Ghép / bỏ ghép: hàng mở / khép tại chỗ
            Collapse {
                width: parent.width
                open: computerRows.revision >= 0 && computerRows.presentCount() > 0
                Item {
                    width: parent.width
                    implicitHeight: list.height + 16
                    height: implicitHeight
                    Column {
                        id: list
                        objectName: "computerList"
                        width: Theme.listWidth(parent, parent.width)
                        Repeater {
                            model: computerRows.model
                            OtherComputersRow {
                                id: computerRow
                                required property int index
                                required property var model
                                rowId: model.rowId
                                json: model.json
                                present: model.present
                                fresh: model.fresh
                                width: list.width
                                rows: computerRows
                                first: computerRows.revision >= 0 && computerRows.presentBefore(computerRow.index) === 0
                                devices: root.bluetoothDevices
                                books: root.libraryBooks.filter(book => book.remote && book.remote.device === computerRow.rowId)
                                busy: root.refreshBusy || root.bluetoothBusy
                                clock: root.now
                                onDiagnose: target => diagnostics.openFor(target)
                                onOpenStudio: id => { root.openStudio(id); Nav.openPeerStudio(id) }
                                onRefresh: root.refresh()
                                onStopWaiting: id => root.stopWaiting(id)
                                onUnpair: target => root.startUnpair(target)
                                onBluetooth: (id, address) => root.setBluetooth(id, address)
                                onPairAgain: target => {
                                    pairFold.expanded = true
                                    codeField.text = ""
                                    root.confirmation = null
                                    root.choose(Logic.isBluetoothHost(target.host) ? target.host : (target.host.indexOf(":") >= 0 ? "[" + target.host + "]" : target.host) + ":" + target.port)
                                }
                            }
                        }
                    }
                }
            }
            HintText {
                id: booksProblemLine
                width: parent.width; text: root.booksProblem
                Reveal { target: booksProblemLine; shown: root.booksProblem !== "" }
                color: Theme.danger
            }
            HintText {
                id: outsideHomeLine
                width: parent.width
                Reveal { target: outsideHomeLine; shown: root.computers.some(computer => computer.error || computer.waking) }
                text: S.s_ngoai_nha_nghe_sach_da_tai_hoac_noi_mang_r_43556c4f
            }
            DevicesFold {
                id: pairFold
                objectName: "pairFold"
                width: parent.width
                storageKey: "other-computers.pair"
                title: S.s_ghep_may_601e4c98
                summary: S.s_co_sach_tren_may_khac_3b7cdd88
                Column {
                    id: columnOfButton
                    width: parent.width
                    spacing: 12
                    Column {
                        width: parent.width
                        spacing: 8
                        Button { objectName: "discover"; kind: "ghost"; icon: "radar"; text: S.s_tu_tim_3f09ad05; busy: root.discovering; onActivated: root.discover() }
                        Collapse {
                            width: parent.width
                            open: root.found !== null && root.found.length > 0
                            Column {
                                id: columnOfItem
                                width: Theme.listWidth(parent, parent.width)
                                Repeater {
                                    model: root.found || []
                                    Item {
                                        id: foundRow
                                        required property var modelData
                                        required property int index
                                        width: columnOfItem.width
                                        implicitHeight: Math.max(foundWords.height, 40) + 16 + (index > 0 ? 1 : 0)
                                        height: implicitHeight
                                        Rectangle { width: parent.width; height: 1; color: Theme.line; Reveal { shown: foundRow.index > 0 }}
                                        Icon { x: 0; y: (foundRow.height - 20 + (foundRow.index > 0 ? 1 : 0)) / 2; name: modelData.kind === "phone" ? "smartphone" : "laptop"; size: 20; color: Theme.text2 }
                                        Column {
                                            id: foundWords
                                            x: 32
                                            y: (foundRow.height + (foundRow.index > 0 ? 1 : 0) - height) / 2
                                            width: parent.width - 32 - 12 - pick.width
                                            OneLineFit { objectName: "discoveredDeviceName"; room: parent.width; text: TextWrap.keepDots(modelData.name); color: Theme.text; baseSize: Theme.sizeBodySmall; font.weight: Theme.weightMedium }
                                            Text { width: parent.width; text: modelData.host + ":" + modelData.port; color: Theme.text2; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; font.pixelSize: Theme.sizeCaption }
                                        }
                                        Item {
                                            id: pick
                                            width: modelData.paired ? pairedText.implicitWidth : chooseButton.width
                                            height: parent.height
                                            x: parent.width - width
                                            Text { id: pairedText; Reveal { shown: modelData.paired } anchors.verticalCenter: parent.verticalCenter; text: S.s_da_ghep_2bd0972f; color: Theme.text2; font.pixelSize: Theme.sizeCaption }
                                            Button { id: chooseButton; Reveal { shown: !modelData.paired } anchors.verticalCenter: parent.verticalCenter; size: "sm"; kind: "ghost"; text: S.s_chon_1171ca97; onActivated: root.choose(modelData.host + ":" + modelData.port) }
                                        }
                                    }
                                }
                            }
                        }
                        Collapse {
                            width: parent.width
                            open: root.found !== null && root.found.length === 0
                            HintText { width: parent.width; text: S.s_chua_thay_thiet_bi_192c6e9e }
                        }
                    }
                    Flow {
                        id: form
                        width: parent.width
                        spacing: 8
                        readonly property real codeWidth: 128
                        readonly property bool stacked: width < 420 + codeWidth + 8 + 90
                        Column {
                            width: form.stacked ? form.width : Math.max(160, form.width - form.codeWidth - 8 - connect.width - 8)
                            spacing: 4
                            Text { width: parent.width; text: S.s_dia_chi_may_kia_e746667e; color: Theme.text2; wrapMode: Text.Wrap; font.pixelSize: Theme.sizeCaption }
                            FormField {
                                id: addressField
                                objectName: "addressField"
                                width: parent.width
                                label: S.s_dia_chi_may_kia_e746667e
                                placeholderText: S.s_192_168_1_20_hoac_dia_chi_bluetooth_326669dc
                                onTextChanged: root.address = text
                                onAccepted: if (root.canPair && !root.pairBusy) root.pair()
                            }
                        }
                        Column {
                            width: form.codeWidth
                            spacing: 4
                            Text { width: parent.width; text: TextWrap.pretty(S.s_pair_code_or_string); color: Theme.text2; wrapMode: Text.Wrap; font.pixelSize: Theme.sizeCaption }
                            FormField {
                                id: codeField
                                objectName: "codeField"
                                width: parent.width
                                label: S.s_ma_6_so_a067b6d9
                                placeholderText: "123456"
                                onTextChanged: {
                                    root.code = text
                                }
                                onAccepted: if (root.canPair && !root.pairBusy) root.pair()
                            }
                        }
                        Item {
                            width: connect.width
                            height: form.stacked ? connect.height : 4 + 16 + 40
                            Button {
                                id: connect
                                objectName: "connectComputer"
                                y: form.stacked ? 0 : parent.height - height
                                kind: "ghost"
                                text: S.s_ket_noi_02ca3cba
                                busy: root.pairBusy
                                enabled: root.canPair
                                onActivated: root.pair()
                            }
                        }
                    }
                    // Toast biến mất sau vài giây; lý do không ghép được ở lại dưới ô địa chỉ cho tới lần thử kế (soát UX a17).
                    Column {
                        width: parent.width
                        Reveal { shown: root.confirmation !== null }
                        spacing: 8
                        HintText { width: parent.width; text: S.s_pair_fingerprint_label + (root.confirmation ? root.confirmation.short : "") }
                        HintText { width: parent.width; text: S.s_pair_fingerprint_help }
                        Button { text: S.s_pair_fingerprint_confirm; enabled: !root.pairBusy; onActivated: if (root.confirmation) root.pair(root.confirmation.fingerprint) }
                    }
                    Collapse {
                        width: parent.width
                        open: root.pairError !== ""
                        Text {
                            objectName: "pairError"
                            width: parent.width
                            text: S.s_chua_ghep_duoc_160c13b4 + root.pairError
                            color: Theme.danger
                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                            font.pixelSize: 14
                        }
                    }
                    Collapse {
                        width: parent.width
                        open: root.unpairedDevices.length > 0
                        Column {
                            width: parent.width
                            spacing: 8
                            HintText { width: parent.width; text: S.s_khac_wi_fi_chon_may_da_ghep_bluetooth_f451876c }
                            Flow {
                                id: flowOfButton
                                width: parent.width
                                spacing: 8
                                Repeater {
                                    model: root.unpairedDevices
                                    Button {
                                        required property var modelData
                                        size: "sm"
                                        kind: "ghost"
                                        icon: "bluetooth"
                                        nameText: true
                                        width: Math.min(implicitWidth, flowOfButton.width)
                                        text: modelData.name + "\u00a0·\u00a0" + Logic.deviceKindLabel(modelData.kind)
                                        onActivated: root.choose(modelData.address)
                                    }
                                }
                            }
                        }
                    }
                    Repeater {
                        model: root.unpairedDevDevices
                        Button {
                            required property var modelData
                            size: "sm"
                            kind: "ghost"
                            icon: "bluetooth"
                            nameText: true
                            width: Math.min(implicitWidth, columnOfButton.width)
                            text: modelData.name + S.s_u00a0_u00a0ban_thu_175857e0
                            onActivated: root.choose(modelData.address + "@dev")
                        }
                    }
                    HintText { width: parent.width; text: S.s_may_kia_cai_dat_thiet_bi_bat_4272e84f + root.syncLabel + S.s_de_lay_ma_ghep_mot_chieu_de_nghe_thu_vien_bea7e639 }
                }
            }
        }
    }

    // ---- Hộp thoại ----
    DevicesUnpair {
        id: unpairDialog
        objectName: "unpairDialog"
        copy: root.asking ? Logic.unpairCopy(root.asking.computer.name, S.s_may_tinh_8eafc226, root.asking.unsent, root.reachable(root.asking.computer)) : null
        busyChoice: root.busyChoice
        error: root.unpairError
        onChoose: choice => root.chooseUnpair(choice)
        onClosed: root.asking = null
    }
    PhoneDiagnostics { id: diagnostics; objectName: "diagnostics"; }
}
