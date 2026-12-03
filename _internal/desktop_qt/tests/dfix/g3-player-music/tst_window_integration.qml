import QtQuick
import QtTest
import ABook

TestCase {
    name:"Dfix3WindowIntegration"
    when:windowShown
    property var win:null
    function cleanupTestCase() {
        Nav.layers=[]
        if(win)win.destroy()
        Nav.stack=null;Nav.windowMode=null;Player.pause()
    }
    function test_actualMainMiniAndNowPlayingShareThePlayer() {
        Platform.reset();DesktopApi.reset();Api.bind(DesktopApi,Theme);Api.loaded=true;Api.preferences={}
        Player.open("width",1,0,true);Player.pause()
        const book=Player.bookId,chapter=Player.chapterId,cursor=Player.clock.position
        const component=Qt.createComponent(Qt.resolvedUrl("../../../qml/Main.qml"))
        compare(component.status,Component.Ready,component.errorString())
        win=component.createObject(null)
        verify(win!==null)
        tryVerify(()=>win.visible && Nav.windowMode!==null)
        tryCompare(findChild(win.contentItem,"startupCover"),"visible",false)
        const mode=Nav.windowMode
        const mini=findChild(win.contentItem,"miniPin").parent.parent
        const shell=findChild(win.contentItem,"mainShell")
        win.openNowPlaying()
        tryVerify(()=>win.nowPlaying!==null && win.nowPlaying.p===1)
        tryCompare(win.nowPlaying,"contentReady",true)
        const originalNow=win.nowPlaying
        mode.enter()
        compare(mode.miniOpacity,0)
        compare(shell.opacity,1)
        compare(mini.opacity,0)
        tryVerify(()=>mode.miniOpacity>0)
        tryCompare(mode,"transitioning",false)
        compare(mode.miniOpacity,1);compare(shell.opacity,0);compare(mini.opacity,1)
        compare(Player.bookId,book);compare(Player.chapterId,chapter);compare(Player.clock.position,cursor)
        mode.expand()
        tryVerify(()=>!mode.transitioning && mode.fullOpacity===1)
        tryVerify(()=>win.nowPlaying!==null && win.nowPlaying.p===1)
        compare(win.nowPlaying,originalNow,"warm expansion reuses the current owner")
        compare(Player.bookId,book);compare(Player.chapterId,chapter);compare(Player.clock.position,cursor)
        win.closeNowPlaying()
        tryVerify(() => originalNow.p === 0)
        tryVerify(()=>win.nowPlaying === null, 10100)
        compare(win.nowPlaying,null,"the closed owner must leave after Main's 8000 ms TTL")
        verify(Player.loaded);compare(Player.bookId,book);compare(Player.clock.position,cursor)
    }
}
