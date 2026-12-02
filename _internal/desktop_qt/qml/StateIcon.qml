import QtQuick
import ABook

Item {
    id: root
    property string name: ""
    property int size: 20
    property color color: Theme.text
    property bool solid: name === "play" || name === "pause" || name === "square"
    property string displayed: ""
    property string previous: ""
    property real blend: 1
    property var contributions: []
    implicitWidth: size
    implicitHeight: size
    width: size
    height: size
    function painted() {
        const result = []
        for (const part of contributions) {
            const weight = part.weight * (1 - blend)
            if (weight > 0) result.push({name: part.name, weight: weight, zoom: Theme.reduceMotion ? 1 : part.zoom + (0.8 - part.zoom) * blend})
        }
        if (displayed !== "" && blend > 0)
            result.push({name: displayed, weight: blend, zoom: Theme.reduceMotion ? 1 : 0.8 + 0.2 * blend})
        return result
    }
    function updateName() {
        if (name === displayed) return
        const composite = painted()
        if (composite.length >= 32 && transition.running) return
        transition.stop()
        previous = displayed
        contributions = composite
        displayed = name
        blend = composite.length ? 0 : 1
        if (composite.length) transition.start()
    }
    onNameChanged: updateName()
    NumberAnimation {
        id: transition
        target: root; property: "blend"; to: 1
        duration: Theme.reduceMotion ? Math.min(120, Theme.motionReduced) : 180
        easing.type: Easing.OutCubic
        onFinished: { root.contributions = []; root.updateName() }
    }
    Repeater {
        model: root.contributions
        Icon {
            required property var modelData
            anchors.centerIn: parent
            name: modelData.name; size: root.size; color: root.color
            solid: name === "play" || name === "pause" || name === "square"
            opacity: modelData.weight * (1 - root.blend)
            scale: Theme.reduceMotion ? 1 : modelData.zoom + (0.8 - modelData.zoom) * root.blend
        }
    }
    Icon {
        anchors.centerIn: parent
        name: root.displayed; size: root.size; color: root.color; solid: root.solid
        opacity: root.blend
        scale: Theme.reduceMotion ? 1 : 0.8 + 0.2 * root.blend
    }
}
