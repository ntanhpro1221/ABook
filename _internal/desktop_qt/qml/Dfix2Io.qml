import QtQuick
import ABook

// One replaceable operation per owner; the shared DesktopApi bounds physical workers.
QtObject {
    id: root
        Component.onCompleted: Keep.hold(root)
    objectName: "g2Io"
    property var api: DesktopApi
    property int generation: 0
    property int jobId: 0
    readonly property bool loading: jobId !== 0
    function cancel() {
        ++generation
        const old = jobId
        jobId = 0
        if (old) api.cancelIo(old)
    }
    function submit(kind, source, done) {
        cancel()
        const mine = generation
        const callback = function(result) {
            if (mine !== root.generation) return
            root.jobId = 0
            done(result)
        }
        if (kind === "image") jobId = api.imageDataAsync(source, callback, root)
        else if (kind === "file") jobId = api.fileBase64Async(source, callback, root)
        else jobId = api.clipboardImageAsync(callback, root)
        return jobId
    }
    function image(source, done) { return submit("image", source, done) }
    function file(source, done) { return submit("file", source, done) }
    function clipboard(done) { return submit("clipboard", "", done) }
    Component.onDestruction: cancel()
}
