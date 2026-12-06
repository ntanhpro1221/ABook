import "UiStrings.js" as S
import "ValuePickerLogic.js" as Values
import "TextWrap.js" as TextWrap
import QtQuick
import QtQuick.Controls.Basic as C
import ABook

// Nhóm "Thiết bị" (DevicesGroup của desktop/SettingsScreen.tsx): hai khối "Máy này" và "Máy đã ghép" do PhoneSync tự dựng, rồi
// "Máy tính khác" (OtherComputers). Chữ và hành vi chép từng chữ từ bản web.
Column {
    id: root
    PhoneSync { id: phone; width: parent.width }
    property var remotePlayers: []
    property var remotePending: ({})
    property string remoteProblem: ""
    property bool remoteSearching: false
    property string bookOwner: ""
    property int bookOwnerGeneration: 0
    function loadBookOwner() {
        const id = Player.bookId, mine = ++bookOwnerGeneration
        bookOwner = ""
        if (!id) return
        Api.quiet("GET", "/api/listen/books/" + encodeURIComponent(id), null, function(reply, error) {
            if (mine !== root.bookOwnerGeneration || Player.bookId !== id || error) return
            const book = reply.book || reply
            root.bookOwner = book.remote && typeof book.remote === "object" ? book.remote.device || "" : ""
        })
    }
    function canLoad(device) {
        return Player.loaded && (device.via === "cast" || (device.via === "peer" ? bookOwner === device.device :
            device.stream || (device.books || []).indexOf(Player.bookId) >= 0))
    }
    Component.onCompleted: { root.loadPlayers(); root.loadBookOwner() }
    Listen { target: Player; function onBookChanged() { root.loadBookOwner() } }
    function finishHandoff(sent, ok) {
        if (!sent || !sent.load || Player.sessionId !== sent.session || Player.bookId !== sent.book || Player.chapterId !== sent.chapter || Player.recordId !== sent.record) return
        if (ok) Player.close()
        else if (sent.wasPlaying) Player.resume()
    }
    DevicesRows { id: remoteRows }
    UiActivity { id: activity; target: root; onResumed: root.loadPlayers() }
    function loadPlayers() {
        Api.call("GET", "/api/remote", null, function(reply, error) {
            if (error) { root.remoteProblem = error; return }
            root.remotePlayers = reply.phones || []
            remoteRows.update(root.remotePlayers.map(device => Object.assign({}, device, {id: device.device})))
            const pending = Object.assign({}, root.remotePending)
            for (const deviceId of Object.keys(pending)) {
                const device = root.remotePlayers.find(item => item.device === deviceId)
                const sent = pending[deviceId]
                if (!sent || !sent.id) continue
                const ack = ((device || {}).acks || []).find(item => item.id === sent.id)
                if (ack || Date.now() - sent.at > 16000) {
                    delete pending[deviceId]
                    root.finishHandoff(sent, !!ack && ack.ok)
                    if (!ack || !ack.ok) root.remoteProblem = ack && ack.message || S.s_chua_lam_duoc_luc_nay_2e7cacde
                }
            }
            root.remotePending = pending
        })
    }
    function sendRemote(device, body) {
        if (root.remotePending[device]) return
        const wasPlaying = Player.playing
        if (body.action === "load") Player.pause()
        const sent = {load: body.action === "load", session: Player.sessionId, book: Player.bookId, chapter: Player.chapterId,
                      record: Player.recordId, wasPlaying: wasPlaying}
        root.remoteProblem = ""
        root.remotePending = Object.assign({}, root.remotePending, {[device]: true})
        Api.call("POST", "/api/remote/" + encodeURIComponent(device), body, function(reply, error) {
            const pending = Object.assign({}, root.remotePending)
            const target = root.remotePlayers.find(item => item.device === device)
            const queued = !error && target && target.via === "remote" && reply.id
            if (queued) pending[device] = Object.assign({}, sent, {id: reply.id, at: Date.now()})
            else delete pending[device]
            root.remotePending = pending
            if (error) root.remoteProblem = error
            if (!queued) root.finishHandoff(sent, !error)
            root.loadPlayers()
        })
    }
    function scanPlayers() {
        if (root.remoteSearching) return
        root.remoteSearching = true
        Api.call("POST", "/api/cast/scan", {}, function(reply, error) {
            if (error) { root.remoteProblem = error; root.remoteSearching = false; return }
            scanWait.restart()
        })
    }
    Timer { interval: 1500; repeat: true; running: activity.running; onTriggered: root.loadPlayers() }
    Timer { id: scanWait; interval: 2500; onTriggered: { root.remoteSearching = false; root.loadPlayers() } }
    SectionBlock {
        objectName: "remotePlayersPanel"
        width: Theme.listWidth(parent, parent.width)
        title: S.s_phat_tren_681e16e1
        SettingsItem {
            width: parent.width
            Column {
                id: remoteList
                width: parent.width; spacing: Theme.s8
                Text {
                    width: parent.width; text: root.remoteProblem
                    Reveal { shown: root.remoteProblem !== "" }
                    color: Theme.danger; font.pixelSize: Theme.sizeBodySmall; wrapMode: Text.Wrap
                    Accessible.role: Accessible.AlertMessage
                }
                Text {
                    width: parent.width
                    Reveal { shown: root.remotePlayers.length === 0 }
                    text: S.s_chua_thay_thiet_bi_192c6e9e; color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
                    wrapMode: Text.Wrap
                }
                Repeater {
                    model: remoteRows.model
                    delegate: Column {
                        id: remoteRow
                        required property string json
                        required property string rowId
                        required property bool present
                        readonly property var device: JSON.parse(json)
                        readonly property bool hasBook: Boolean(device.bookId) && device.chapterId !== null
                        readonly property bool pending: Boolean(root.remotePending[device.device])
                        width: remoteList.width; spacing: Theme.s8
                        Reveal { target: remoteRow; shown: remoteRow.present }
                        Timer { running: !remoteRow.present; interval: (Theme.reduceMotion ? Theme.motionReduced : Theme.motionFastOut) + 80; onTriggered: remoteRows.drop(remoteRow.rowId) }
                        objectName: "remoteDevice_" + device.device
                        Text {
                            width: parent.width; text: TextWrap.keepDots(remoteRow.device.name)
                            color: Theme.text; font.pixelSize: Theme.sizeBody; font.weight: Theme.weightMedium; wrapMode: Text.Wrap
                        }
                        Text {
                            width: parent.width
                            text: TextWrap.keepDots(remoteRow.hasBook ? remoteRow.device.chapterTitle + "\u00a0·\u00a0" + remoteRow.device.bookTitle : S.s_chua_co_gi_adba6b1d)
                            color: Theme.text2; font.pixelSize: Theme.sizeBodySmall; wrapMode: Text.Wrap
                        }
                        Text {
                            Reveal { shown: remoteRow.pending }
                            text: S.s_dang_cho_4257d45b
                            color: Theme.text2; font.pixelSize: Theme.sizeCaption
                        }
                        Button {
                            id: remoteLoad
                            kind: "ghost"
                            Reveal { target: remoteLoad; shown: root.canLoad(remoteRow.device) }
                            enabled: !remoteRow.pending; text: S.s_phat_tren_681e16e1
                            onActivated: {
                                const body = {action: "load", bookId: Player.bookId, chapterId: Player.chapterId, seconds: Player.clock.position}
                                if (remoteRow.device.via === "cast") body.record = Player.recordId
                                root.sendRemote(remoteRow.device.device, body)
                            }
                        }
                        Flow {
                            width: parent.width; spacing: Theme.s8
                            Reveal { shown: remoteRow.hasBook }
                            Button { kind: "ghost"; text: S.s_chuong_truoc_4750f9e9; enabled: !remoteRow.pending; onActivated: root.sendRemote(remoteRow.device.device, {action: "previous"}) }
                            IconButton { icon: "skip-back"; tip: S.s_lui_toi_15_giay_5f952fd6; enabled: !remoteRow.pending; onActivated: root.sendRemote(remoteRow.device.device, {action: "skip", seconds: -15}) }
                            IconButton { icon: "skip-forward"; tip: S.s_lui_toi_15_giay_5f952fd6; enabled: !remoteRow.pending; onActivated: root.sendRemote(remoteRow.device.device, {action: "skip", seconds: 15}) }
                            Button { kind: "ghost"; text: remoteRow.device.playing ? S.s_tam_dung_67635815 : S.s_phat_343e7e48; enabled: !remoteRow.pending; onActivated: root.sendRemote(remoteRow.device.device, {action: remoteRow.device.playing ? "pause" : "play"}) }
                            Button { kind: "ghost"; text: S.s_chuong_sau_17d1bd20; enabled: !remoteRow.pending; onActivated: root.sendRemote(remoteRow.device.device, {action: "next"}) }
                        }
                        Column {
                            width: parent.width; spacing: Theme.s8
                            Reveal { shown: remoteRow.hasBook && remoteRow.device.via === "cast" }
                            Text {
                                width: parent.width; wrapMode: Text.Wrap
                                text: S.s_hen_gio_ngu_21073488 + "\u00a0·\u00a0" + (!remoteRow.device.sleep ? S.s_tat_3286064e : remoteRow.device.sleep.kind === "chapter" ? S.s_het_chuong_f1d590bb : S.s_0_phut_2596d212(Math.ceil(remoteRow.device.sleep.left / 60)))
                                color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
                            }
                            Text { text: Values.formatNumber(Values.SPECS.speed, 1) + "×"; color: Theme.text2; font.pixelSize: Theme.sizeCaption }
                            Flow {
                                width: parent.width; spacing: Theme.s8
                                Repeater {
                                    model: [0, 15, 30, 45, 60]
                                    Button {
                                        required property int modelData
                                        kind: "ghost"; text: modelData === 0 ? S.s_tat_3286064e : S.s_0_phut_2596d212(modelData)
                                        enabled: !remoteRow.pending
                                        onActivated: root.sendRemote(remoteRow.device.device, {action: "sleep", minutes: modelData})
                                    }
                                }
                                Button { kind: "ghost"; text: S.s_het_chuong_f1d590bb; enabled: !remoteRow.pending; onActivated: root.sendRemote(remoteRow.device.device, {action: "sleep", endOfChapter: true}) }
                            }
                            C.Slider {
                                id: remoteVolume
                                objectName: "remoteVolume_" + remoteRow.device.device
                                Reveal { target: remoteVolume; shown: typeof remoteRow.device.volume === "number" && (!remoteRow.device.capabilities || remoteRow.device.capabilities.volume) }
                                width: Math.min(240, parent.width); height: 44
                                from: 0; to: 100; stepSize: 1; value: remoteRow.device.volume || 0
                                enabled: !remoteRow.pending
                                Accessible.name: S.s_am_luong_5dafca26
                                onPressedChanged: if (!pressed && enabled) root.sendRemote(remoteRow.device.device, {action: "volume", level: Math.round(value)})
                                onMoved: if (!pressed) root.sendRemote(remoteRow.device.device, {action: "volume", level: Math.round(value)})
                                background: Rectangle {
                                    x: remoteVolume.leftPadding; y: (remoteVolume.height - height) / 2
                                    width: remoteVolume.availableWidth; height: 4; radius: height / 2; color: Theme.line
                                    Rectangle { width: remoteVolume.visualPosition * parent.width; height: parent.height; radius: height / 2; color: Theme.accent }
                                }
                                handle: Rectangle {
                                    x: remoteVolume.leftPadding + remoteVolume.visualPosition * (remoteVolume.availableWidth - width)
                                    y: (remoteVolume.height - height) / 2
                                    width: 14; height: 14; radius: width / 2; color: Theme.text
                                    border.width: remoteVolume.activeFocus ? 2 : 0; border.color: Theme.focus
                                }
                            }
                            Text {
                                Reveal { shown: typeof remoteRow.device.volume === "number" && (!remoteRow.device.capabilities || remoteRow.device.capabilities.volume) }
                                font.features: {"tnum": 1} // tnum-ok: remote volume percentage
                                text: S.s_am_luong_0_0a64b489(Math.round(remoteVolume.value))
                                color: Theme.text2; font.pixelSize: Theme.sizeCaption
                            }
                        }
                    }
                }
                Button {
                    objectName: "findRemotePlayers"; kind: "ghost"; text: S.s_tu_tim_3f09ad05
                    busy: root.remoteSearching; onActivated: root.scanPlayers()
                }
            }
        }
    }
    SectionBlock {
        width: Theme.listWidth(parent, parent.width)
        title: S.s_may_tinh_khac_8c7c9cae
        SettingsItem {
            width: parent.width
            OtherComputers { id: computers; objectName: "pairedComputers"; width: parent.width }
        }
    }
}
