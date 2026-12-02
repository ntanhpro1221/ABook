import QtQuick
import QtTest
import ABook
import "../../../qml" as App

Item {
    id: host
    width: 900; height: 800
    Text { text: "I/O fixture"; color: Theme.text; font.family: Theme.family }
    QtObject {
        id: fake
        property int nextId: 0
        property var jobs: ({})
        property var cancelled: []
        function imageDataAsync(source, done, owner) { return submit(source, done) }
        function fileBase64Async(source, done, owner) { return submit(source, done) }
        function clipboardImageAsync(done, owner) { return submit("clipboard", done) }
        function submit(source, done) { const id = ++nextId; jobs[id] = {source: source, done: done}; return id }
        function cancelIo(id) { cancelled.push(id) }
        // Deliberately deliver after cancellation to exercise caller generation guards.
        function finish(id, data) { jobs[id].done({ok: true, data: data, error: ""}); delete jobs[id] }
    }
    QtObject {
        id: remoteStore
        property string peer: "peer-a"
        property bool remote: true
        property var info: ({})
        property var studioState: ({missing: false})
        property var posts: []
        property var reply: null
        property var covers: []
        property var coverReplies: []
        property var refreshed: []
        property var avatars: []
        function refresh(id) { refreshed.push(id) }
        function editedCast(id) {}
        function quiet(method, path, body, done) { if (method === "POST") avatars.push({path: path, body: body}); done({available: false, pending: false}, ""); return 0 }
        function request(method, path, body, done) {
            if (path === "/api/sources/upload") { posts.push({peer: peer, method: method, path: path, body: body}); reply = done }
            else if (path.endsWith("/cover")) { covers.push({method: method, path: path, body: body}); coverReplies.push(done) }
            else done(200, path === "/api/voices" ? [] : path === "/api/scan" ? {files: [], missing: [], subfolders: []} : {})
            return posts.length
        }
        function errorText(status, data) { return "fixture error" }
    }
    Component { id: helper; App.Dfix2Io { api: fake } }
    Component { id: project; App.NewProjectStore { store: remoteStore; active: false } }
    Component { id: coverEditor; App.CoverEditor { store: remoteStore } }
    Component { id: editBook; App.EditBook {} }
    Component { id: avatarEditor; App.AvatarEditor { store: remoteStore } }
    Component { id: volumeEditor; App.VolumeEditor { width: 500 } }
    TestCase {
        name: "G2Io"
        when: windowShown
        function initTestCase() { compare(qtG2Raster.capture(host.Window.window).width, Math.round(host.Window.window.width * host.Screen.devicePixelRatio)) }
        function init() {
            DesktopApi.reset(); Api.bind(DesktopApi, Theme); Api.loaded = true
            fake.jobs = {}; fake.cancelled = []; remoteStore.peer = "peer-a"; remoteStore.posts = []; remoteStore.reply = null
            remoteStore.covers = []; remoteStore.coverReplies = []; remoteStore.refreshed = []
            remoteStore.avatars = []
        }
        function test_newPickAndCancelIgnoreStale() {
            const io = createTemporaryObject(helper, host)
            let results = []
            const a = io.image("a", r => results.push(r.data))
            const b = io.image("b", r => results.push(r.data))
            fake.finish(a, "old")
            verify(io.loading); compare(results, [])
            fake.finish(b, "new")
            compare(results, ["new"]); verify(!io.loading)
            const c = io.clipboard(r => results.push(r.data))
            io.cancel(); fake.finish(c, "cancelled old")
            compare(results, ["new"])
            verify(fake.cancelled.indexOf(a) >= 0); verify(fake.cancelled.indexOf(c) >= 0)
        }
        function inject(editor) { const io = findChild(editor, "g2Io"); verify(io); io.api = fake; return io }
        function book(id) { return {id: id, title: "Book " + id, chapters: [{id: 1}, {id: 2}], volumes: [{id: 1, number: 1, title: "One", chapters: [{id: 1}]}, {id: 2, number: 2, title: "Two", chapters: [{id: 2}]}]} }
        function test_coverNewPickAndBookSwitch() {
            const p = createTemporaryObject(coverEditor, host, {book: book("a")}), io = inject(p)
            p.loadImage("a.png", false); const a = io.jobId
            p.book = Object.assign({}, p.book, {title: "Refreshed metadata"})
            compare(io.jobId, a)
            p.loadImage("b.png", false); const b = io.jobId
            fake.finish(a, "old"); compare(remoteStore.covers.length, 0)
            fake.finish(b, "new"); compare(remoteStore.covers.length, 1); compare(remoteStore.covers[0].body.image, "new")
            p.book = book("c")
            remoteStore.coverReplies[0](200, {})
            compare(remoteStore.refreshed, [])
            p.loadImage("c.png", false); fake.finish(io.jobId, "current")
            remoteStore.coverReplies[1](200, {})
            compare(remoteStore.refreshed, ["c"])
        }
        function test_editCloseAndReopenIgnoreOldImage() {
            const p = createTemporaryObject(editBook, host), io = inject(p)
            p.begin(book("a")); p.loadCoverImage("a.png"); const old = io.jobId
            p.close(); p.begin(book("b")); fake.finish(old, "old")
            compare(DesktopApi.requests.filter(r => r.method === "PUT").length, 0)
            p.loadCoverImage("b.png"); fake.finish(io.jobId, "new")
            const writes = DesktopApi.requests.filter(r => r.method === "PUT")
            compare(writes.length, 1); compare(writes[0].path, "/api/books/b/cover"); compare(writes[0].body.image, "new")
        }
        function test_coverSearchReplyCannotRefreshAnotherBook() {
            const p = createTemporaryObject(coverEditor, host, {book: book("a")})
            const search = findChild(p, "coverSearchPanel"), box = findChild(p, "coverSearchBox")
            box.show(); search.begin("a", "fixture"); search.choose({url: "https://fixture.invalid/cover.jpg"})
            compare(remoteStore.covers.length, 1)
            p.book = book("b"); verify(!box.open)
            remoteStore.coverReplies[0](200, {})
            compare(remoteStore.refreshed, []); verify(!p.choosing)
        }
        function test_avatarClosePreventsUpload() {
            const p = createTemporaryObject(avatarEditor, host), io = inject(p)
            p.begin({bookId: "a", person: {name: "Person"}}); p.loadImage("a.png"); const old = io.jobId
            p.close(); fake.finish(old, "data:image/png;base64,old")
            verify(!p.saving); compare(remoteStore.avatars.length, 0)
            p.begin({bookId: "b", person: {name: "New person"}}); p.loadImage("b.png")
            fake.finish(io.jobId, "data:image/png;base64,new")
            compare(remoteStore.avatars.length, 1); compare(remoteStore.avatars[0].path, "/api/books/b/avatar")
            compare(remoteStore.avatars[0].body.data, "new"); compare(remoteStore.avatars[0].body.character, "New person")
        }
        function test_volumeCapturesIdAndRejectsResetRemovedOrRevertedRow() {
            const p = createTemporaryObject(volumeEditor, host, {book: book("a")}), io = inject(p)
            p.picking = 1; p.loadImage("a.png", 1); p.picking = 2
            fake.finish(io.jobId, "one"); compare(p.rows[0].image, "one"); compare(p.rows[1].image, undefined)
            p.loadImage("b.png", 2); const removed = io.jobId
            p.rows = p.rows.filter(v => v.id !== 2); fake.finish(removed, "removed"); compare(p.rows.length, 1)
            p.loadImage("c.png", 1); const reverted = io.jobId
            p.useBookCover(1); fake.finish(reverted, "old"); compare(p.rows[0].image, null)
            p.loadImage("d.png", 1); const old = io.jobId
            p.book = book("b"); fake.finish(old, "old book"); compare(p.rows[0].image, undefined)
            p.loadImage("save.png", 1)
            const saving = io.jobId
            p.save()
            compare(DesktopApi.requests.filter(r => r.method === "PUT").length, 0)
            fake.finish(saving, "saved image")
            p.save()
            const writes = DesktopApi.requests.filter(r => r.method === "PUT")
            compare(writes.length, 2)
            compare(writes[0].path, "/api/books/b/volumes")
            compare(writes[1].path, "/api/books/b/volumes/1/cover")
            compare(writes[1].body.image, "saved image")
            verify(p.rows.every(row => row.image === undefined))
        }
        function makeProject() {
            const p = createTemporaryObject(project, host)
            verify(p)
            p.sourceIo.api = fake
            return p
        }
        function source(name) { return {name: name, local: "D:/fixture/" + name, path: "", size: 3} }
        function test_uploadWaitsForEncodeAndPreservesPayload() {
            const p = makeProject()
            p.upload([source("a.txt")], false)
            compare(remoteStore.posts.length, 0)
            fake.finish(p.sourceIo.jobId, "YWJj")
            compare(remoteStore.posts.length, 1)
            compare(remoteStore.posts[0].body.name, "a.txt"); compare(remoteStore.posts[0].body.data, "YWJj")
            compare(remoteStore.posts[0].method, "POST")
            remoteStore.reply(200, {folder: "remote-folder", path: "remote-folder/a.txt"})
            compare(p.draft.paths, ["remote-folder/a.txt"]); compare(p.uploading, null)
        }
        function test_cancelDuringEncodeNeverPosts() {
            const p = makeProject(); p.upload([source("a.txt")], false)
            const id = p.sourceIo.jobId
            p.cancelUpload(); fake.finish(id, "YWJj")
            compare(remoteStore.posts.length, 0); compare(p.uploading, null); compare(p.draft.paths, [])
        }
        function test_resetAndPeerChangeIgnoreOldUpload() {
            const p = makeProject(); p.upload([source("a.txt"), source("b.txt")], false)
            fake.finish(p.sourceIo.jobId, "YWJj")
            const old = remoteStore.reply
            remoteStore.peer = "peer-b"
            old(200, {folder: "old", path: "old/a.txt"})
            compare(remoteStore.posts.length, 1); compare(p.draft.paths, []); compare(p.sendJob, null)
            p.upload([source("new.txt")], false)
            const id = p.sourceIo.jobId
            p.reset(); fake.finish(id, "YWJj")
            compare(remoteStore.posts.length, 1); compare(p.draft.paths, [])
        }
        function test_stopInFlightKeepsArrivedFile() {
            const p = makeProject(); p.upload([source("a.txt"), source("b.txt")], false)
            fake.finish(p.sourceIo.jobId, "YWJj")
            p.cancelUpload()
            verify(p.uploading !== null)
            remoteStore.reply(200, {folder: "remote", path: "remote/a.txt"})
            compare(remoteStore.posts.length, 1); compare(p.draft.paths, ["remote/a.txt"]); compare(p.uploading, null)
        }
    }
}
