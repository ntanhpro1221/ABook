import QtQuick
import ABook

// Gốc chung của mọi lớp nổi (Modal, Popover). `z` chỉ xếp hạng giữa các anh em cùng cha: lớp khai báo sâu trong một màn (hay đứng trước trang
// trong cùng một khung) sẽ bị phần còn lại của trang vẽ đè lên, kể cả khi z của nó lớn. Vì vậy mỗi lớp tự dời mình lên gốc của cửa sổ
// (Window.contentItem) ngay khi có cửa sổ: ở đó z là thật - trên mọi màn, thanh bên và dải tiêu đề của Main, dưới lời báo (90) và chú thích (100).
// Chỗ khai báo chỉ còn quyết định ai sở hữu lớp (huỷ cùng chỗ khai báo); không nơi dùng nào phải tự đặt `parent`.
WindowLayerHost {
    id: root
    anchors.fill: parent
    // Native owner: nơi khai báo (cha lúc dựng): ai sở hữu lớp này; dùng cho phép thử tìm lớp theo trang đã mở nó
    property real baseZ: 50
    // Reparenting must retain the declaration's stacking relationship. A menu
    // opened inside a dialog belongs above that dialog, including its backdrop.
    z: {
        let above = baseZ
        for (let node = owner; node; node = node.parent)
            if (node.windowLayer === true) above = Math.max(above, node.z + 1)
        return above
    }
}
