import QtQuick
import QtQuick.Dialogs
import ABook

// Native picker construction belongs to the pick action, not its closed editor.
// Cancelling an unfinished open retires the intent without forcing incubation.
Dfix0Deferred {
    id: root
    property string title: ""
    property var nameFilters: []
    readonly property url selectedFile: item ? item.selectedFile : ""
    property bool _requested: false
    property int _openGeneration: -1
    signal accepted()
    sourceComponent: FileDialog {
        title: root.title
        nameFilters: root.nameFilters
    }
    Listen {
        target: root.item
        function onAccepted() {
            if (!root._requested || root._openGeneration !== root.generation) return
            root._requested = false
            root.accepted()
        }
        function onRejected() { root._requested = false; root._openGeneration = -1 }
    }
    function open() {
        _requested = true
        invoke(picker => { root._openGeneration = root.generation; picker.open() })
    }
    function close() {
        _requested = false
        _openGeneration = -1
        dismiss()
        if (item) item.close()
    }
}
