import QtQuick
import ABook
import "UiStrings.js" as S
import "EditBookLogic.js" as Logic

// Local text-book pronunciation only. This editor never submits Studio wishes.
Modal {
    id: root
    objectName: "readAlongReadingEditor"
    title: S.s_doc_tu_nay_la_00b9f99e
    panelWidth: 512
    property string bookId: ""
    property string surface: ""
    property string draft: ""
    property string problem: ""
    property bool saving: false
    property bool ready: false
    property int generation: 0
    property var allowed: null
    function begin(id, word, permitted) {
        if (saving || !id || !word || !permitted || !permitted()) return
        bookId = id; surface = word; draft = ""; problem = ""; ready = false; allowed = permitted
        const mine = ++generation
        show()
        Api.quiet("GET", "/api/books/" + encodeURIComponent(id) + "/readings", null, function(data, error) {
            if (mine !== root.generation || !root.open) return
            root.problem = error || ""
            root.ready = !error
            const entry = ((data || {}).readings || []).find(r => r.surface === word)
            if (entry) root.draft = entry.spoken || ""
        })
    }
    function save() {
        const said = Logic.cleanSpoken(draft)
        if (saving || !ready || !said || !allowed || !allowed()) return
        const id = bookId, word = surface, mine = generation
        saving = true
        // Recheck current server authority before writing. A stale open editor
        // cannot acquire rights from another book or a former local connection.
        Api.quiet("GET", "/api/listen/books/" + encodeURIComponent(id), null, function(meta, error) {
            if (mine !== root.generation || !root.open || !root.allowed()) { root.saving = false; return }
            const book = (meta || {}).book || meta || {}, caps = book.capabilities || {}
            if (error || !caps.readings || caps.link || Api.info.listenOnly) {
                root.saving = false; root.problem = error || S.s_chua_lam_duoc_luc_nay_2e7cacde; return
            }
            Api.quiet("PUT", "/api/books/" + encodeURIComponent(id) + "/readings", {surface: word, spoken: said}, function(data, failure) {
                if (mine !== root.generation) return
                root.saving = false
                root.problem = failure || ""
                if (!failure) { Api.editedBook(id); root.close() }
            })
        })
    }
    onClosed: { ++generation; ready = false; saving = false }
    Column {
        width: parent.width
        spacing: Theme.s12
        Text {
            objectName: "readAlongReadingLabel"
            width: parent.width
            text: S.s_cach_doc_cho_d0061fb3 + root.surface
            wrapMode: Text.Wrap
            color: Theme.text
            font.family: Theme.family
            font.pixelSize: Theme.sizeBodySmall
        }
        FormField {
            objectName: "readAlongReadingField"
            width: parent.width
            label: S.s_cach_doc_cho_d0061fb3 + root.surface
            text: root.draft
            enabled: root.ready && !root.saving
            onTextChanged: if (root.draft !== text) root.draft = text.slice(0, 200)
            onAccepted: root.save()
        }
        Text {
            width: parent.width
            text: root.problem
            Reveal { shown: root.problem !== "" }
            wrapMode: Text.Wrap
            color: Theme.danger
            font.pixelSize: Theme.sizeBodySmall
        }
        Button {
            objectName: "readAlongReadingSave"
            text: S.s_luu_e91f26c0
            busy: root.saving
            enabled: root.ready && !!Logic.cleanSpoken(root.draft) && !root.saving
            onActivated: root.save()
        }
    }
}
