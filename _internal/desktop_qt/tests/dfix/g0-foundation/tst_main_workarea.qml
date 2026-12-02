import QtQuick
import QtTest
import ABook
import "../../../qml" as App

// Actual Main bindings and shell layout; native frame conversion is tested
// separately by window_matrix.cpp. This never changes physical display modes.
TestCase {
    id: test
    name: "G0MainWorkArea"
    when: windowShown
    property var win: null
    // The software WindowChrome stub cannot remove the platform's default
    // decoration. Model that responsibility here; real frames stay in the
    // separate Win32 matrix with unchanged outer-rectangle assertions.
    Component { id: mainFactory; App.Main { flags: Qt.Window | Qt.FramelessWindowHint } }
    function initTestCase() {
        Platform.reset(); DesktopApi.reset()
        const tracks = []
        for (let i=0; i<24; ++i) tracks.push({link:"fixture:"+i,title:"Track "+i,
            creator:"Fixture",duration:180,bpm:80,style:"ambient",bytes:2400000,
            lufs:-16,saved:true,downloaded:true})
        const list = {tracks:tracks,count:24,error:"",missingBytes:0,saved:{count:24,bytes:57600000}}
        DesktopApi.responses = {
            "GET /api/music/library":{status:200,data:list},
            "GET /api/music/library?saved=1":{status:200,data:list},
            "GET /api/music/library/meta":{status:200,data:{styles:[],emotions:[],playlists:[],error:""}},
            "GET /api/music/library/downloads":{status:200,data:{active:{},failed:{}}},
            "GET /api/music/local":{status:200,data:{tracks:[],analyzer:false}}
        }
        Api.bind(DesktopApi, Theme); Api.loaded = true
        Api.preferences = {theme:"light"}; Nav.layers = []
        win = mainFactory.createObject(null)
        verify(win !== null)
        tryCompare(findChild(win.contentItem, "startupCover"), "visible", false)
        tryCompare(findChild(win.contentItem, "screenStack"), "ready", true)
        compare(findChild(win.contentItem,"navigationPendingIndicator").delayMs,0)
        compare(findChild(win.contentItem,"nowPlayingPendingIndicator").delayMs,0)
    }
    function cleanupTestCase() {
        Nav.layers = []; win.destroy(); Nav.stack = null; Nav.windowMode = null
        Platform.reset(); Theme.reduceMotion = false
    }
    function test_matrix_data() {
        const rows = []
        for (const size of [[1280,800],[1920,1080],[2560,1440]])
            for (const scale of [1,1.25,1.5])
                for (const mode of ["light","dark"])
                    rows.push({tag:size.join("x")+"-"+scale+"-"+mode,
                        width:Math.floor(size[0]/scale)-16,
                        height:Math.floor((size[1]-48)/scale)-16,mode:mode})
        return rows
    }
    function fits(area) {
        const observed = JSON.stringify({area:area,rect:Qt.rect(win.x,win.y,win.width,win.height),minimum:[win.minimumWidth,win.minimumHeight]})
        verify(win.minimumWidth <= area.width && win.minimumHeight <= area.height)
        verify(win.x >= area.x && win.y >= area.y,observed)
        verify(win.x + win.width <= area.x + area.width,observed)
        verify(win.y + win.height <= area.y + area.height,observed)
    }
    function test_matrix(data) {
        Theme.mode = data.mode
        const area = Qt.rect(-400,32,data.width,data.height)
        Platform.availableWorkArea = area
        // Main receives the stub's workAreaChanged signal, just as it receives
        // the real WindowChrome notification. No minimum is forced by the test.
        tryCompare(win,"clientArea",area)
        Platform.setSetting("window","8000,8000,8000,8000,0")
        win.restoreGeometry(); win.refitWindow()
        fits(area)
        // Inspect the resized client after anchors/positioners have polished.
        verify(waitForRendering(win.contentItem))
        const stack = findChild(win.contentItem,"screenStack")
        const shell = findChild(win.contentItem,"mainShell")
        const title = shell.children.find(item => item.minimizeButton !== undefined)
        verify(title !== undefined)
        for (const index of [0,3,1,2]) {
            stack.show(index); tryCompare(stack,"busy",false,10000)
            verify(stack.topPage(index) !== null)
            verify(stack.width > 0 && stack.height > 0)
            const at = stack.mapToItem(win.contentItem,0,0)
            verify(at.x >= 0 && at.y >= 0)
            verify(at.x + stack.width <= win.width + 1)
            verify(at.y + stack.height <= win.height + 1)
            fits(area)
        }
        for (const button of [title.minimizeButton,title.maximizeButton,title.closeButton]) {
            const at = button.mapToItem(win.contentItem,0,0)
            verify(at.x >= 0 && at.y >= 0 && at.x + button.width <= win.width + 1)
            verify(button.width >= 32 && button.height >= 32)
        }
    }
}
