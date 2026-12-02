import QtQuick
import QtTest
import ABook

Item {
    id: host
    width:1280; height:800
    Component { id: factory; MusicScreen { width:1280;height:800 } }
    TestCase {
        name:"Dfix3MusicSoak"
        when:windowShown
        function test_keyedDelegatesStayBoundedAfterThirtyCycles() {
            Platform.reset();DesktopApi.reset();Api.bind(DesktopApi,Theme);Api.loaded=true
            Theme.reduceMotion=false;Nav.uiVisible=true;Nav.layers=[]
            DesktopApi.responses={
                "GET /api/music/library/meta":{status:200,data:{styles:[],emotions:[],playlists:[]}},
                "GET /api/music/library":{status:200,data:{tracks:[],count:0}},
                "GET /api/music/library?saved=1":{status:200,data:{tracks:[],count:0}},
                "GET /api/music/library/downloads":{status:200,data:{}},
                "GET /api/music/local":{status:200,data:{tracks:[]}}
            }
            const screen=createTemporaryObject(factory,host)
            verify(screen!==null)
            const loader=findChild(screen,"musicSavedPane")
            tryVerify(()=>loader.status===Loader.Ready)
            const view=loader.item.view
            const rows=[]
            for(let i=0;i<40;++i) rows.push({link:"fixture:"+i,title:"Track "+i,duration:120})
            screen.savedList={tracks:rows,count:rows.length};wait(250)
            const initial=view.contentItem.children.filter(item=>item.track!==undefined).length
            for(let cycle=0;cycle<30;++cycle) {
                screen.savedList={tracks:rows.slice(1),count:rows.length-1};wait(160)
                screen.savedList={tracks:rows,count:rows.length};wait(160)
                console.log("G3MUSICSOAK "+JSON.stringify({cycle:cycle,delegates:view.contentItem.children.filter(item=>item.track!==undefined).length,modelRows:view.count}))
            }
            wait(10000)
            const finalCount=view.contentItem.children.filter(item=>item.track!==undefined).length
            verify(finalCount<=initial+2,"retired delegates must return to the viewport/pool bound: "+initial+" -> "+finalCount)
            compare(view.count,40)
            console.log("G3MUSICSOAK_FINAL "+JSON.stringify({initial:initial,final:finalCount,modelRows:view.count,paneOwners:findChild(screen,"musicLibraryPane").item===null?1:2}))
        }
    }
}
