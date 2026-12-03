import QtQuick
import QtTest
import "../../width/VisualReady.js" as VisualReady
import ABook

Item {
    id: host
    width: 1280; height: 800
    Component { id: musicFactory; MusicScreen { width: host.width; height: host.height } }
    Component { id: previewFactory; MusicPreviewBar { width: 320; height: implicitHeight } }
    Component { id: miniFactory; MiniPlayer { width: 360; height: implicitHeight } }
    Component { id: barFactory; PlayerBar { width: 1000 } }
    Component { id: nowFactory; NowPlaying { width: 1200; height: 800 } }
    Component { id: detailFactory; MusicTrackDetail {} }
    Component { id: modeFactory; QtObject { property bool pinned: false; property bool transitioning: false; property real miniOpacity: 1; property int expansions: 0; function expand() { ++expansions } } }
    TestCase {
        name: "Dfix3PlayerMusic"
        when: windowShown
        function init() {
            Platform.reset(); DesktopApi.reset(); Api.bind(DesktopApi, Theme)
            Api.loaded = true; Nav.uiVisible = true; Nav.layers = []; Theme.reduceMotion = false
            DesktopApi.responses = {
                "GET /api/music/library": {status: 200, data: {tracks: [], count: 0}},
                "GET /api/music/library?saved=1": {status: 200, data: {tracks: [], count: 0}},
                "GET /api/music/library/meta": {status: 200, data: {}},
                "GET /api/music/library/downloads": {status: 200, data: {}},
                "GET /api/music/local": {status: 200, data: {tracks: []}}
            }
        }
        function cleanup() { qtAnimationClock.end(); Nav.layers = []; Theme.reduceMotion = false; Player.pause() }
        function tracks() {
            return [0,1,2,3].map(i => ({link: "https://music.test/" + i, title: "Track " + i, creator: "Fixture", duration: 120}))
        }
        function savedView(screen) {
            const loader = findChild(screen, "musicSavedPane")
            tryVerify(() => loader.status === Loader.Ready)
            return loader.item.view
        }
        function test_removeKeepsPayloadAndAnimatesDisplacement() {
            const screen = createTemporaryObject(musicFactory, host)
            verify(screen !== null)
            VisualReady.waitForSettledFrame(this, host.Window.window, host, qtVisualReady)
            screen.savedList = {tracks: tracks(), count: 4}
            const view = savedView(screen)
            tryCompare(view, "count", 4); VisualReady.waitForSettledFrame(this, host.Window.window, view, qtVisualReady)
            const removed = view.itemAtIndex(1), survivor = view.itemAtIndex(2)
            verify(removed !== null && survivor !== null)
            const oldY = survivor.y, payload = removed.track.title
            const footerY = view.footerItem.mapToItem(view,0,0).y
            qtAnimationClock.begin()
            screen.savedList = {tracks: [tracks()[0], tracks()[2], tracks()[3]], count: 3}
            view.forceLayout()
            compare(removed.track.title, payload)
            fuzzyCompare(survivor.y, oldY, 1)
            fuzzyCompare(view.footerItem.mapToItem(view,0,0).y,footerY,1,"footer must not jump into departing rows")
            qtAnimationClock.step(1); qtAnimationClock.step(30)
            verify(removed.opacity > 0 && removed.opacity < 1, "outgoing must fade: " + removed.opacity + ", retiring=" + removed.retiring)
            compare(removed.track.title, payload, "payload survives exit")
            verify(survivor.y < oldY && survivor.y > removed.y, "remaining row must move continuously")
            verify(view.footerItem.mapToItem(view,0,0).y<footerY,"footer follows row displacement")
            qtAnimationClock.step(160)
            compare(view.count, 3)
            compare(survivor.track.link, tracks()[2].link)
        }
        function test_tabPreservesOutgoingGeometryAndReducedFade() {
            const screen = createTemporaryObject(musicFactory, host)
            verify(screen !== null); VisualReady.waitForSettledFrame(this, host.Window.window, host, qtVisualReady)
            screen.savedList = {tracks: tracks(), count: 4}
            const view = savedView(screen), oldY = view.mapToItem(host,0,0).y
            const oldModel = view.model
            screen.part = 1
            fuzzyCompare(view.mapToItem(host,0,0).y, oldY, 1)
            compare(view.model, oldModel)
            const saved = findChild(screen,"musicSavedPane"), library = findChild(screen,"musicLibraryPane")
            tryVerify(() => library.status === Loader.Ready)
            tryCompare(screen, "tabProgress", 1)
            Theme.reduceMotion = true
            qtAnimationClock.begin()
            screen.part = 0
            qtAnimationClock.step(1); qtAnimationClock.step(50)
            verify(saved.opacity > 0 && library.opacity > 0)
            compare(saved.x, 0); compare(library.x, 0)
            compare(saved.transform[0].x, 0); compare(library.transform[0].x, 0)
            qtAnimationClock.step(80)
            compare(screen.tabProgress, 0)
        }
        function test_previewBounds_data() { return [{tag:"catalog", length:58},{tag:"edge",length:247}] }
        function test_previewBounds(data) {
            const preview = createTemporaryObject(previewFactory, host, {track:{title:"A long track title ".repeat(20).slice(0,data.length)}})
            verify(preview !== null)
            const text = findChild(preview,"musicPreviewText")
            verify(text.y >= 0)
            verify(text.y + text.height <= preview.body.height)
            verify(preview.height >= preview.body.height + preview.gap)
        }
        function test_miniEdgeTargetsUseModeClock() {
            const mode = createTemporaryObject(modeFactory,host)
            const mini = createTemporaryObject(miniFactory,host,{windowMode:mode})
            const pin = findChild(mini,"miniPin"), expand = findChild(mini,"miniExpand")
            verify(pin.width >= 32 && pin.height >= 32); verify(expand.width >= 32 && expand.height >= 32)
            mouseClick(pin,1,1); compare(mode.pinned,true)
            mouseClick(expand,expand.width-1,expand.height-1); compare(mode.expansions,1)
            mode.transitioning = true
            verify(!mini.enabled)
            mode.transitioning = false; mode.miniOpacity = 0
            verify(!mini.enabled)
        }
        function test_reducedPlayerPageChangesGeometryOnlyWhileInvisible() {
            Player.open("width",1,0,true); Player.pause()
            const page = createTemporaryObject(nowFactory,host,{width:792})
            verify(page !== null)
            page.show(); tryVerify(() => page.p === 1)
            tryCompare(page,"contentReady",true)
            Theme.reduceMotion = true
            const title = findChild(page,"nowChapterTitle")
            verify(title !== null)
            const before = title.mapToItem(page,0,0).y
            let opacityAtLayoutChange = -1
            page.pageTChanged.connect(function() { opacityAtLayoutChange = page.pageOpacity })
            qtAnimationClock.begin()
            page.page = 1
            compare(page.pageT,0,"the visible old layout survives the request")
            fuzzyCompare(title.mapToItem(page,0,0).y,before,1)
            qtAnimationClock.step(1); qtAnimationClock.step(30)
            verify(page.pageOpacity > 0 && page.pageOpacity < 1)
            compare(page.pageT,0)
            fuzzyCompare(title.mapToItem(page,0,0).y,before,1)
            qtAnimationClock.step(30)
            compare(page.pageT,1)
            compare(opacityAtLayoutChange,0,"geometry changes at the fade midpoint")
            qtAnimationClock.step(60)
            compare(page.pageOpacity,1,"the full transition uses 120 ms")
            page.close()
        }
        function test_voiceAlertCancelledWhenSessionChangesDuringIncubation() {
            Player.open("width",1,0,true); Player.pause()
            const bar = createTemporaryObject(barFactory,host)
            verify(bar !== null)
            bar.voiceFromAlert()
            const generation = bar.voiceAlertGeneration
            Player.close()
            verify(bar.voiceAlertGeneration > generation)
            wait(300) // fixed: proves absence - a stale voice alert cannot open a popup
            verify(!Nav.popupOpen, "a stale alert must not open over a closed/new session")
        }
        function test_backCancelsPendingPopupWithoutClosingNowPlaying() {
            Player.open("width",1,0,true); Player.pause()
            const page = createTemporaryObject(nowFactory,host)
            verify(page !== null)
            verify(!page.contentReady)
            compare(findChild(page,"nowChapterList"),null)
            page.show()
            const more = findChild(page,"nowMoreMenu")
            more.show()
            verify(!more.ready)
            Nav.back()
            compare(page.open,true)
            compare(more.open,false)
            tryCompare(page,"contentReady",true)
            wait(200) // fixed: proves absence - Back keeps the pending popup closed
            compare(more.open,false)
            compare(Nav.layers.length,1)
            page.close()
        }
        function test_sameBookReopenCancelsPendingVoiceAlert() {
            Player.open("width",1,0,true);Player.pause()
            const bar=createTemporaryObject(barFactory,host)
            verify(bar!==null)
            bar.voiceFromAlert()
            const generation=bar.voiceAlertGeneration
            Player.open("width",1,0,true);Player.pause()
            verify(bar.voiceAlertGeneration>generation,"bookChanged must invalidate an alert even when bookId is unchanged")
            wait(300) // fixed: proves absence - a stale voice alert cannot open a popup
            verify(!Nav.popupOpen)
        }
        function test_detailKeepsExitPayloadAndRejectsAnOlderSameLinkReply() {
            const path="GET /api/music/library/track?link=fixture"
            DesktopApi.delayed=true
            DesktopApi.responses[path]={status:200,data:{title:"Old request",link:"fixture"}}
            const detail=createTemporaryObject(detailFactory,host)
            verify(detail!==null)
            detail.show("fixture",null)
            const old=DesktopApi.pending[0];DesktopApi.pending=[]
            DesktopApi.responses[path]={status:200,data:{title:"Latest request",link:"fixture"}}
            detail.reload();DesktopApi.finish();old()
            compare(detail.detail.title,"Latest request")
            tryVerify(() => detail.shown === 1)
            qtAnimationClock.begin();detail.close();qtAnimationClock.step(1);qtAnimationClock.step(60)
            verify(detail.shown>0 && detail.shown<1)
            compare(detail.detail.title,"Latest request","closing must keep the payload throughout exit")
            qtAnimationClock.step(160);compare(detail.shown,0)
        }
    }
}
