import QtQuick
import QtTest
import ABook

Item {
    id: host
    width: 1280; height: 800
    Rectangle { anchors.fill: parent; color: Theme.bg }
    Component { id: factory; MusicScreen {} }
    TestCase {
        name: "Dfix3MusicViewport"
        when: windowShown
        function init() {
            Platform.reset(); DesktopApi.reset(); Api.bind(DesktopApi,Theme)
            Api.loaded=true; Nav.layers=[]; Nav.uiVisible=true; Platform.keyboardNav=true
            DesktopApi.responses={
                "GET /api/music/library/meta":{status:200,data:{styles:[],emotions:[],playlists:[]}},
                "GET /api/music/library":{status:200,data:{tracks:[],count:0}},
                "GET /api/music/library?saved=1":{status:200,data:{tracks:[],count:0}},
                "GET /api/music/library/downloads":{status:200,data:{}},
                "GET /api/music/local":{status:200,data:{tracks:[]}}
            }
        }
        function cleanup() { Clip.stop(); Nav.layers=[]; Theme.mode="auto" }
        function test_previewLeavesTheListVisible_data() {
            const out=[]
            const dpr=host.Window.window.devicePixelRatio
            // 853x501 also reserves the taskbar from the 1280x752 target work
            // area at 150%; the fixture must not clamp it back to 960x600.
            for(const size of [[1280,800],[1920,1080],[2560,1440],[853,533],[853,501]])
                for(const theme of ["light","dark"]) for(const chars of [58,247])
                    out.push({tag:size.join("x")+"-"+theme+"-"+chars,w:size[0]===853?853:Math.round(size[0]/dpr),h:size[0]===853?size[1]:Math.round(size[1]/dpr),theme:theme,chars:chars})
            return out
        }
        function test_previewLeavesTheListVisible(data) {
            host.width=data.w;host.height=data.h
            host.Window.window.width=data.w;host.Window.window.height=data.h
            Theme.mode=data.theme
            const screen=createTemporaryObject(factory,host,{width:data.w,height:data.h})
            verify(screen!==null)
            const saved=findChild(screen,"musicSavedPane")
            tryVerify(()=>saved.status===Loader.Ready)
            const title=data.chars===58 ? "Big drums.Distant.Long tail.Attack variations x6(7lrs).wav" : "Long track title ".repeat(20).slice(0,data.chars)
            const track={link:"fixture:preview",title:title,duration:120}
            screen.savedList={tracks:[track],count:1}
            Clip.current="library:"+track.link
            const preview=findChild(screen,"musicPreviewBar")
            tryVerify(()=>preview.visible && preview.opacity===1)
            const text=findChild(preview,"musicPreviewText"),view=saved.item.view
            verify(text.y>=0 && text.y+text.height<=preview.body.height)
            const bottom=view.mapToItem(screen,0,view.height).y
            verify(bottom<=preview.y, "list viewport must end above the preview")
            const parts=findChild(screen,"musicParts")
            verify(parts.visible)
            console.log("G3VIEWPORT "+JSON.stringify({width:data.w,height:data.h,dpr:host.Window.window.devicePixelRatio,theme:data.theme,chars:data.chars,textHeight:text.height,bodyHeight:preview.body.height,listBottom:bottom,previewTop:preview.y}))
            if(data.chars===247 && (data.w===1280 || data.w===853)) {
                host.Window.window.update();waitForRendering(host)
                const args=Qt.application.arguments, output=String(args[args.indexOf("-o")+1]).split(",")[0].replace(/\\/g,"/")
                const image=output.slice(0,output.lastIndexOf("."))+"-"+data.tag+".png"
                console.log("G3CAPTURE "+JSON.stringify({image:image,args:args}))
                const snapshot=grabImage(host)
                verify(snapshot.width>0 && snapshot.height>0,"capture only the owned Qt surface")
                snapshot.save(image)
            }
        }
        function test_staleLibraryReplyCannotReplaceLatestResults() {
            const screen=createTemporaryObject(factory,host,{width:1280,height:800})
            verify(screen!==null)
            const saved=findChild(screen,"musicSavedPane")
            tryVerify(()=>saved.status===Loader.Ready)
            DesktopApi.delayed=true
            DesktopApi.responses["GET /api/music/library?saved=1"]={status:200,data:{tracks:[{link:"old",title:"Old reply"}],count:1}}
            screen.refresh()
            const old=DesktopApi.pending[0]
            DesktopApi.pending=[]
            DesktopApi.responses["GET /api/music/library?saved=1"]={status:200,data:{tracks:[{link:"new",title:"New reply"}],count:1}}
            screen.refresh(); DesktopApi.finish(); old()
            compare(screen.savedList.tracks[0].link,"new")
        }
    }
}
