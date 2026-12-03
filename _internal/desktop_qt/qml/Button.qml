import QtQuick
import ABook

// Nút (Button của shared/ui.tsx; DESIGN.md mục 6): chính (nền hổ phách, chữ mực-trên-nhấn), chữ (`ghost`: chữ --accent-text, rê chuột nền
// --hover) và nguy hiểm (nền --danger-soft chữ --danger, rê chuột nền đỏ đậm lên). Cao 40 mọi cỡ;
// sm 13 px đệm 12, md 14 px đệm 14, lg 15 px đệm 20 bo góc bìa. `wrap`: chữ dài (đường dẫn, tên mục) xuống dòng, nút cao thêm thay vì rộng
// hơn khung (WRAP_LABEL). `busy`: đang chạy việc - vòng xoay thay icon, vẫn giữ tiêu điểm; `activated` không phát khi busy (busyClick),
// nên nút có `busy` nối việc vào onActivated thay vì onClicked.
// Mỗi màn chỉ một nút chính. `kind: "text"` = `ghost` (tên cũ của D1).
Interactive {
    id: root
    property string text: ""
    property string icon: ""
    property string kind: "primary"     // "primary" | "ghost" (= "text") | "danger"
    property string size: "md"          // "sm" | "md" | "lg"
    property bool wrap: false
    // Chữ là TÊN dữ liệu người dùng (tên thiết bị, tên tập): một dòng qua OneLineFit (thu tới Theme.oneLineMinScale), vẫn không vừa bề
    // ngang nút thì xuống dòng - không cắt, không đếm như nhãn (máy dò R14). Bề ngang nút do nơi dùng giới hạn (vd min(implicitWidth, khung)).
    property bool nameText: false
    // Self-changing value in the label (download %): digits keep one width so the label changes in place (check_ticks T4).
    property bool tabular: false
    property bool pending: false
    property bool busy: false
    property int ownedRequest: 0
    readonly property bool working: busy || ownedRequest > 0
    Listen { target: Api; function onRequestDone(id) { if (root.ownedRequest === id) root.ownedRequest = 0 } }
    property var reserve: []
    readonly property real reservedWidth: reserve.reduce((widest, value) => Math.max(widest, metrics.advanceWidth(value)), 0)
    FontMetrics { id: metrics; font: label.font }
    readonly property bool primary: kind === "primary"
    readonly property bool danger: kind === "danger"
    readonly property bool outline: kind === "outline"
    readonly property int pad: size === "sm" ? 12 : size === "lg" ? 20 : 14
    readonly property bool showsIcon: icon !== ""
    readonly property real iconBox: showsIcon ? 16 + (size === "sm" ? 6 : 8) : 0
    readonly property color ink: primary ? Theme.accentInk : danger ? Theme.danger : outline ? Theme.text : !enabled || busy ? Theme.text3 : Theme.accentText
    // `wrap`: dòng cao 1,25 mà Qt dồn phần dư xuống DƯỚI chữ - chữ nổi cao hơn tâm nút 1/8 dòng. Hạ khối chữ đúng phần ấy (leading-[1.25]
    // của web chia đều hai bên), icon đứng giữa dòng đầu khi chữ gãy nhiều dòng (máy dò IconText).
    // Tên đi qua OneLineFit chỉ khi cần (Loader): nút thường không mang thêm Text đo nào.
    readonly property Item labelBox: nameText && fitBox.item ? fitBox : label
    readonly property int labelLines: nameText && fitBox.item ? fitBox.item.lineCount : label.lineCount
    readonly property real slot: (nameText ? labelBox.height : label.implicitHeight) / Math.max(1, labelLines)
    readonly property real halfLeading: wrap && !nameText ? slot * 0.1 : 0
    signal activated()

    Accessible.role: Accessible.Button
    Accessible.name: text
    implicitHeight: Math.max(Theme.buttonHeight, (nameText ? labelBox.height : label.implicitHeight) + 8)
    implicitWidth: Math.max(nameText ? (fitBox.item ? fitBox.item.naturalWidth : 0) : label.implicitWidth, reservedWidth) + iconBox + 2 * pad
    opacity: enabled && !working ? 1 : 0.45
    // Mờ như MỘT nhóm như opacity của CSS (disabled:opacity-45): mờ từng lớp thì chữ 45% chồng lên nền 45% thành chữ nâu nhạt trên khối
    // nâu (Lead soát 0.4.151 lượt 2, "Lưu tên" tối); dựng nhóm vào một lớp rồi mới mờ - chữ vẫn đậm trên nền như web
    layer.enabled: opacity < 1
    Behavior on opacity { NumberAnimation { duration: Theme.motionFast } }
    onClicked: {
        if (working) return
        const before = Api.requestSerial
        root.activated()
        if (Api.requestSerial !== before && Api.requestsPending[Api.requestSerial]) root.ownedRequest = Api.requestSerial
    }

    Rectangle {
        anchors.fill: parent
        radius: Theme.radiusControl
        color: root.primary ? Theme.accent : root.danger ? Theme.dangerSoft : "transparent"
        border.width: root.outline ? 1 : 0
        border.color: Theme.controlLine
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: root.primary ? Theme.pressInk : root.danger ? Theme.danger : Theme.hover
            opacity: root.primary ? (root.pressed ? Theme.pressShade : root.hovered ? 0.04 : 0)
                                  : root.danger ? (root.hovered || root.pressed ? 0.16 : 0)
                                                : (root.hovered || root.pressed ? 1 : 0)
            Behavior on opacity { NumberAnimation { duration: root.pressed ? Theme.motionFastOut : Theme.motionFast } }
        }
    }
    Item {
        id: lead
        Reveal { shown: root.showsIcon }
        x: Math.max(root.pad, (root.width - root.implicitWidth) / 2 + root.pad)
        width: 16
        height: 16
        // Tên (nameText) cao đúng một dòng ở cỡ gốc: icon đứng giữa dòng đầu (slot / 2); `wrap` dòng 1,25 thì giữa phần chữ của dòng đầu.
        y: (root.wrap || root.nameText) && root.labelLines > 1 ? root.labelBox.y + root.slot / (root.nameText ? 2 : 2.5) - height / 2 : (root.height - height) / 2
        StateIcon {
            anchors.centerIn: parent
            Reveal { shown: !wait.shown }
            name: root.icon
            size: 16
            color: root.ink
        }
        PendingIndicator { id: wait; anchors.centerIn: parent; width: 16; height: 16; pending: root.working || root.pending; color: root.ink }
    }
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.height - 3
        width: Math.max(0, root.width - 2 * root.pad)
        height: 2
        radius: height / 2
        color: root.ink
        opacity: !root.showsIcon && (root.working || root.pending) ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.motionFast } }
        PendingIndicator { anchors.centerIn: parent; width: 2; height: 2; pending: parent.opacity > 0; color: root.ink }
    }
    Text {
        id: label
        visible: !root.nameText
        x: root.showsIcon ? lead.x + root.iconBox : Math.max(root.pad, (root.width - implicitWidth) / 2)
        width: Math.max(0, Math.min(implicitWidth, root.width - x - root.pad))
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: root.halfLeading
        text: root.text
        color: root.ink
        wrapMode: root.wrap ? Text.WrapAtWordBoundaryOrAnywhere : Text.NoWrap
        horizontalAlignment: Text.AlignHCenter
        lineHeight: root.wrap ? 1.25 : 1
        font.pixelSize: root.size === "lg" ? Theme.sizeBody : Theme.sizeBodySmall   // như web: sm/md text-body-small, lg text-body
        font.weight: Theme.weightMedium
        font.features: root.tabular ? ({"tnum": 1}) : ({})  // tnum-ok: only when the label carries a self-changing percent (tabular), as VoiceNote
    }
    Loader {
        id: fitBox
        active: root.nameText
        readonly property real start: root.showsIcon ? lead.x + root.iconBox : root.pad
        x: root.showsIcon ? start : Math.max(root.pad, (root.width - width) / 2)
        anchors.verticalCenter: parent.verticalCenter
        sourceComponent: OneLineFit {
            objectName: "buttonDeviceName"
            room: Math.max(0, root.width - fitBox.start - root.pad)
            text: root.text
            color: root.ink
            horizontalAlignment: Text.AlignHCenter
            baseSize: root.size === "lg" ? Theme.sizeBody : Theme.sizeBodySmall
            font.weight: Theme.weightMedium
        }
    }
}
