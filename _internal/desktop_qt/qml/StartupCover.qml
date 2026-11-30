import QtQuick
import ABook

// All startup phases use the launcher's nominal background, including dark mode.
Rectangle {
    id: root
    objectName: "startupCover"
    property bool ready: false
    property bool revealStarted: false
    readonly property bool revealing: revealStarted
    property url logoSource: "qrc:/brand/glyph-512.png"
    color: Theme.iconBackground
    visible: opacity > 0
    enabled: visible
    opacity: 1

    function canReveal(backendFailed, libraryReady, libraryError, preferencesReady, preferencesFailed) {
        return backendFailed || libraryError || (libraryReady && (preferencesReady || preferencesFailed))
    }

    // Keep startup clicks, hover and wheel input above the first content.
    TapShield { holdsWheel: true }

    Image {
        anchors.centerIn: parent
        width: 160
        height: 160
        source: root.logoSource
        fillMode: Image.PreserveAspectFit
    }

    NumberAnimation {
        id: reveal
        target: root
        property: "opacity"
        from: 1
        to: 0
        duration: Theme.reduceMotion ? Theme.motionReduced : Theme.motionSlow
        easing.type: Easing.OutCubic
    }
    function beginReveal() {
        if (revealStarted) return
        revealStarted = true
        reveal.start()
    }
    onReadyChanged: if (ready) Later.call(root, root.beginReveal)
    Component.onCompleted: if (ready) Later.call(root, root.beginReveal)
}
