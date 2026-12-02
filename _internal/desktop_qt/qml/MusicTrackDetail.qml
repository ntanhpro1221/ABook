import "UiStrings.js" as S
import QtQuick
import ABook
import "MusicLibraryLogic.js" as Logic
import "SizeFormat.js" as Size

// Chi tiết một bài của Kho nhạc (TrackSheet.tsx của web): tên · người sáng tác; nút Dùng (chế độ chọn), Nghe thử, Tải về / Huỷ tải % / Xoá bản tải,
// Không tự chọn bài này (chế độ chọn: chặn bài ở cuốn ấy - overrides.banned như web); "Vì sao bài này" (cảm xúc đoạn cạnh cảm xúc bài, 3 cảm
// xúc khớp nhất - chỉ khi đoạn có cảm xúc); 13 cảm xúc thành thanh 0-100 % giảm dần, nhãn tiếng Việt của danh mục; năng lượng, nhịp, phong cách,
// độ dài, có lời, giấy phép, các danh sách phát; ghi công + "Mở trang nguồn". `playing`: hộp "Bài đang phát" (Lưu / Bỏ lưu, Xem trong kho, Đổi bài).
Modal {
    id: root
    objectName: "musicTrackDetail"
    property string link: ""
    property var context: null              // {book, scene}: "Vì sao bài này"
    property var meta: null                 // /api/music/library/meta (nhãn)
    property var downloads: null
    property bool picking: false
    property bool playing: false
    property bool previewing: false
    property bool previewLoading: false
    property bool online: true
    property var detail: null
    property bool loading: false
    property string problem: ""
    property int requestGeneration: 0
    onOpenChanged: if (!open) { ++requestGeneration; loading = false }
    signal preview()
    signal save()
    signal unsave()
    signal cancelDownload()
    signal use()
    signal ban()
    signal openLibrary(string title)
    signal swap()
    readonly property var load: detail ? Logic.loadOf(detail, downloads) : ({kind: "none"})
    title: playing ? S.s_bai_dang_phat_3c20c832 : (detail ? detail.title || "" : "")
    description: detail ? [playing ? detail.title || "" : "", detail.creator || ""].filter(part => part !== "").join("\u00a0·\u00a0") : ""
    panelWidth: 560

    function show(next, nextContext) {
        link = next || ""
        context = nextContext || null
        reload()
        open = true
    }
    function reload() {
        if (!link) return
        const generation = ++requestGeneration
        loading = true
        problem = ""
        let path = "/api/music/library/track?link=" + encodeURIComponent(link)
        if (context && context.book && context.scene) path += "&book=" + encodeURIComponent(context.book) + "&scene=" + encodeURIComponent(context.scene)
        const asked = link
        Api.quiet("GET", path, null, function(data, error) {
            if (asked !== root.link || generation !== root.requestGeneration) return
            loading = false
            problem = error || ""
            detail = error ? null : data
        })
    }

    DestructiveConfirm { id: remove; title: S.s_delete_download_question
        description: S.s_delete_download_description(root.detail ? root.detail.title || "" : "", Size.formatSize(root.detail ? root.detail.bytes || 0 : 0))
        onAccepted: root.unsave()
    }
    Column {
        width: root.bodyWidth
        spacing: Theme.s16
        InlineError { width: parent.width; message: root.problem; onRetry: root.reload() }
        MusicArt {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 160; height: 160
            track: root.detail || ({})
            Reveal { shown: !!root.detail }
        }
        Text {
            id: artCredit
            width: parent.width
            text: root.detail && root.detail.art ? root.detail.art.credit || "" : ""
            Reveal { shown: artCredit.text !== "" }
            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
            color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
        }
        Text {
            Reveal { shown: !root.detail }
            text: root.loading ? S.s_dang_tai_465b1987 : S.s_chua_tai_duoc_bai_nay_d66f95b6
            color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
        }
        Row {
            Reveal { shown: !!root.detail && !root.playing }
            width: parent.width
            spacing: Theme.s8
            Button {
                width: (parent.width - parent.spacing) / 2
                objectName: "musicDetailPreview"
                text: root.previewing && root.previewLoading ? S.s_buffering : root.previewing && !Clip.paused ? S.s_tam_dung_67635815 : S.s_nghe_thu_fa024065
                icon: root.previewing && !Clip.paused ? "pause" : "play"
                pending: root.previewing && root.previewLoading
                enabled: root.online || root.load.kind === "done"
                onActivated: root.preview()
            }
            Button {
                width: (parent.width - parent.spacing) / 2
                objectName: "musicDetailDownload"
                kind: "outline"
                tabular: true
                text: root.load.kind === "loading" ? S.s_stop_download + (root.load.percent !== null && root.load.percent !== undefined ? "\u00a0·\u00a0" + S.s_percent(root.load.percent) : "")
                    : root.load.kind === "done" ? S.s_xoa_ban_tai_4b461f4a : root.load.kind === "failed" ? S.s_tai_tiep_1efbd854 : S.s_tai_ve_9b5bdb44
                icon: root.load.kind === "loading" ? "square" : root.load.kind === "done" ? "trash" : "download"
                enabled: root.online || root.load.kind === "done" || root.load.kind === "loading"
                Accessible.name: root.load.kind === "done" ? S.s_xoa_ban_tai_4b461f4a : text
                onActivated: root.load.kind === "loading" ? root.cancelDownload() : root.load.kind === "done" ? remove.show() : root.save()
            }
        }
        Collapse {
            width: parent.width
            open: !!root.detail && (root.picking || root.playing)
            Flow {
                width: parent.width
                spacing: Theme.s8
                Collapse { width: musicUse.implicitWidth; open: root.picking; Button { id: musicUse; objectName: "musicDetailUse"; text: S.s_dung_7927ca4e; kind: "ghost"; onActivated: root.use() } }
                Collapse {
                    width: musicSave.implicitWidth
                    open: root.playing
                    Button {
                        id: musicSave
                        objectName: "musicDetailSave"
                        text: root.detail && root.detail.saved ? S.s_bo_luu_2fd51455 : S.s_luu_e91f26c0
                        kind: root.detail && root.detail.saved ? "ghost" : "primary"
                        onActivated: root.detail && root.detail.saved ? remove.show() : root.save()
                    }
                }
                Collapse { width: musicView.implicitWidth; open: root.playing; Button { id: musicView; text: S.s_xem_trong_kho_2a139d05; kind: "ghost"; onActivated: root.openLibrary(root.detail ? root.detail.title || "" : "") } }
                Collapse { width: musicSwap.implicitWidth; open: root.playing && !!root.context; Button { id: musicSwap; text: S.s_doi_bai_7b81488f; kind: "ghost"; onActivated: root.swap() } }
                Collapse { width: musicBan.implicitWidth; open: root.picking; Button { id: musicBan; text: S.s_khong_tu_chon_02ae1742; kind: "ghost"; onActivated: root.ban() } }
            }
        }
        Collapse { width: parent.width; open: root.previewing; MusicListeningProgress { width: parent.width } }
        // Vì sao bài này
        Column {
            id: columnOfItem
            Reveal { shown: !!(root.detail && root.detail.why && root.detail.why.matches.length) }
            width: parent.width
            spacing: Theme.s8
            Text { text: S.s_vi_sao_bai_nay_f681e004; color: Theme.text; font.pixelSize: Theme.sizeBody; font.weight: Theme.weightMedium }
            Text {
                width: parent.width; wrapMode: Text.Wrap
                text: root.detail && root.detail.why && root.detail.why.matches.length ? S.s_doan_va_bai_cung_0_music(Logic.labelOf(root.meta ? root.meta.emotions : [], root.detail.why.matches[0].id)) : ""
                color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
            }
            Row {
                spacing: Theme.s16
                Row {
                    spacing: Theme.s4
                    Rectangle { width: 16; height: 4; anchors.verticalCenter: parent.verticalCenter; color: Theme.text3 }
                    Text { text: S.s_doan_nay_82d01522; color: Theme.text2; font.pixelSize: Theme.sizeCaption }
                }
                Row {
                    spacing: Theme.s4
                    Rectangle { width: 16; height: 4; anchors.verticalCenter: parent.verticalCenter; color: Theme.accent }
                    Text { text: S.s_bai_nay_d9683a01; color: Theme.text2; font.pixelSize: Theme.sizeCaption }
                }
            }
            Repeater {
                model: root.detail && root.detail.why ? root.detail.why.matches : []
                delegate: Item {
                    required property var modelData
                    width: columnOfItem.width
                    height: Math.max(28, whyLabel.implicitHeight)
                    Text { id: whyLabel; width: 120; anchors.verticalCenter: parent.verticalCenter; text: Logic.labelOf(root.meta ? root.meta.emotions : [], modelData.id); color: Theme.text2; font.pixelSize: Theme.sizeBodySmall; wrapMode: Text.Wrap }
                    Column {
                        x: 128; width: parent.width - x; spacing: 4; anchors.verticalCenter: parent.verticalCenter
                        LevelBar { width: parent.width; height: 4; score: modelData.scene; ink: Theme.text3; label: whyLabel.text + ": " + S.s_doan_nay_82d01522 }
                        LevelBar { width: parent.width; height: 4; score: modelData.track; label: whyLabel.text + ": " + S.s_bai_nay_d9683a01 }
                    }
                }
            }
        }
        Column {
            Reveal { shown: !!(root.detail && root.detail.emotions && root.detail.emotions.length) }
            width: parent.width
            spacing: 4
            Text { text: S.s_cam_xuc_05c1aee0; color: Theme.text; font.pixelSize: Theme.sizeBody; font.weight: Theme.weightMedium; bottomPadding: Theme.s4 }
            Repeater {
                model: root.detail ? root.detail.emotions || [] : []
                delegate: Bar {
                    required property var modelData
                    objectName: "musicEmotion"
                    label: Logic.labelOf(root.meta ? root.meta.emotions : [], modelData.id)
                    score: modelData.score
                }
            }
        }
        Column {
            id: columnOfItem2
            Reveal { shown: !!root.detail }
            width: parent.width
            Text { text: S.s_thong_tin_4aa16c92; color: Theme.text; font.pixelSize: Theme.sizeBody; font.weight: Theme.weightMedium; bottomPadding: Theme.s8 }
            Repeater {
                model: {
                    const d = root.detail
                    if (!d) return []
                    const rows = []
                    const energy = Logic.energyPercent(d.arousal)
                    if (energy !== null) rows.push([S.s_nang_luong_1b9cc9af, S.s_percent(energy)])
                    if (d.bpm > 0) rows.push([S.s_nhip_8a75919d, S.s_0_nhip_phut_3c154e09(Math.round(d.bpm))])
                    if (d.style) rows.push([S.s_phong_cach_d80ae8d9, Logic.labelOf(root.meta ? root.meta.styles : [], d.style)])
                    if (d.duration) rows.push([S.s_do_dai_5e055f59, Logic.clock(d.duration)])
                    if (d.vocals >= 0.5) rows.push([S.s_co_loi_4b381f10, null])
                    if (d.license) rows.push([S.s_giay_phep_b609ade1, Logic.licenseLabel(d.license, d.licenseUrl)])
                    if (d.playlists && d.playlists.length) rows.push([S.s_co_trong_1312af9f, d.playlists.map(item => item.name).join(", ")])
                    if (d.attribution) rows.push([S.s_ghi_cong_9c291f64, d.attribution])
                    if (String(d.landing || "").indexOf("https://") === 0) rows.push([S.s_nguon_c76d57b3, S.s_mo_trang_nguon_af980960, d.landing])
                    return rows
                }
                delegate: Item {
                    required property var modelData
                    width: columnOfItem2.width
                    height: Math.max(name.height, modelData[2] ? source.height : value.height) + Theme.s8
                    Text { id: name; width: 140; text: modelData[0]; color: Theme.text2; font.pixelSize: Theme.sizeBodySmall; wrapMode: Text.Wrap }
                    Text { id: value; x: 140; width: parent.width - 140; Reveal { shown: modelData[1] !== null && !modelData[2] } text: modelData[1] || ""; color: Theme.text; font.pixelSize: Theme.sizeBodySmall; wrapMode: Text.Wrap }
                    Icon { x: 140; Reveal { shown: modelData[1] === null } name: "check"; size: 16; color: Theme.success }
                    TextLink { id: source; x: 140; width: parent.width - 140; Reveal { shown: !!modelData[2] } text: modelData[1] || ""; accent: true; onClicked: Qt.openUrlExternally(modelData[2]) }
                }
            }
        }
    }

    component Bar: Item {
        property string label: ""
        property real score: 0
        width: parent ? parent.width : 0
        height: 24
        Text { width: 120; anchors.verticalCenter: parent.verticalCenter; text: parent.label; color: Theme.text2; font.pixelSize: Theme.sizeBodySmall; elide: Text.ElideNone; wrapMode: Text.Wrap }
        LevelBar {
            // The score column grows with its text (never "97" / "%"): the bar takes what is left.
            x: 128; width: parent.width - 128 - Math.max(52, scoreText.implicitWidth + 8); height: 6
            anchors.verticalCenter: parent.verticalCenter
            score: parent.score; label: parent.label
        }
        ClockLabel {
            id: scoreText
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
            text: S.s_percent(Logic.percent(parent.score)); color: Theme.text2; font.pixelSize: Theme.sizeBodySmall
        }
    }
}
