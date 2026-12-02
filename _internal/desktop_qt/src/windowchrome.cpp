#include "windowchrome.h"

#include <QWKQuick/quickwindowagent.h>

#include <QCursor>
#include <QQuickItem>
#include <QRectF>
#include <QGuiApplication>
#include <QScreen>
#include <qpa/qplatformwindow.h>
#ifdef Q_OS_WIN
#define NOMINMAX
#include <windows.h>
#endif

WindowChrome::WindowChrome(QObject *parent) : QObject(parent), m_agent(new QWK::QuickWindowAgent(this)) {}

static QRectF inwardRect(const QRectF &rect) {
    const qreal left = qCeil(rect.left()), top = qCeil(rect.top());
    // QScreen rounds native work areas to logical integers. Reserve one
    // logical pixel at the far edges before the inverse DPI conversion.
    return QRectF(left, top, qMax(qreal(1), qFloor(rect.right())-left-1), qMax(qreal(1), qFloor(rect.bottom())-top-1));
}

bool WindowChrome::attach(QQuickWindow *window, QQuickItem *titleBar, QQuickItem *minimize, QQuickItem *maximize, QQuickItem *close) {
    if (!m_agent->setup(window))
        return false;
    m_agent->setTitleBar(titleBar);
    m_titleBar = titleBar;
    m_agent->setSystemButton(QWK::WindowAgentBase::Minimize, minimize);
    m_agent->setSystemButton(QWK::WindowAgentBase::Maximize, maximize);
    m_agent->setSystemButton(QWK::WindowAgentBase::Close, close);
    connect(window, &QWindow::screenChanged, this, [this](QScreen *screen) {
        m_frameMargins = {};
        watchScreen(screen);
        emit workAreaChanged();
    });
    // Displays added after startup need the same work-area/DPI subscriptions.
    // Removal can strand a saved rectangle even before screenChanged arrives.
    connect(qGuiApp, &QGuiApplication::screenAdded, this, [this](QScreen *screen) {
        watchScreen(screen);
        emit workAreaChanged();
    });
    connect(qGuiApp, &QGuiApplication::screenRemoved, this, [this] {
        m_frameMargins = {};
        emit workAreaChanged();
    });
    for (auto *screen : QGuiApplication::screens()) watchScreen(screen);
    emit workAreaChanged();
    return true;
}

void WindowChrome::watchScreen(QScreen *screen) {
    if (!screen) return;
    connect(screen, &QScreen::availableGeometryChanged, this, &WindowChrome::workAreaChanged, Qt::UniqueConnection);
    connect(screen, &QScreen::logicalDotsPerInchChanged, this, &WindowChrome::workAreaChanged, Qt::UniqueConnection);
    connect(screen, &QScreen::geometryChanged, this, &WindowChrome::workAreaChanged, Qt::UniqueConnection);
}

QMarginsF WindowChrome::effectiveFrameMargins(QQuickWindow *window) const {
    if (!window) return {};
    QMarginsF margins(window->frameMargins());
#ifdef Q_OS_WIN
    // QWindowKit removes Qt's reported frame margins, but QWindowsWindow's
    // geometry/min-track conversion still includes the invisible Win32 border.
    // Measure that conversion in native pixels rather than adding a guessed
    // DPI-scaled border constant to the QML minimum size.
    if (window->handle()) {
        const auto hwnd = reinterpret_cast<HWND>(window->winId());
        RECT outer{};
        if (!IsIconic(hwnd) && !IsZoomed(hwnd) && GetWindowRect(hwnd, &outer)) {
            const auto native = window->handle()->geometry();
            const qreal dpr = window->devicePixelRatio();
            const QMarginsF actual((native.x()-outer.left)/dpr, (native.y()-outer.top)/dpr,
                                  (outer.right-native.x()-native.width())/dpr, (outer.bottom-native.y()-native.height())/dpr);
            if (actual.left() >= 0 && actual.top() >= 0 && actual.right() >= 0 && actual.bottom() >= 0 &&
                actual.left() < 128 && actual.top() < 128 && actual.right() < 128 && actual.bottom() < 128)
                m_frameMargins = actual;
        }
        margins = QMarginsF(qMax(margins.left(), m_frameMargins.left()), qMax(margins.top(), m_frameMargins.top()),
                            qMax(margins.right(), m_frameMargins.right()), qMax(margins.bottom(), m_frameMargins.bottom()));
    }
#endif
    return margins;
}

QRectF WindowChrome::clientWorkArea(QQuickWindow *window) const {
    const auto *screen = window && window->screen() ? window->screen() : QGuiApplication::primaryScreen();
    const QRectF area = screen ? screen->availableGeometry() : QRect(0, 0, 1280, 800);
    return inwardRect(window ? area.marginsRemoved(effectiveFrameMargins(window)) : area);
}

QRectF WindowChrome::fitRect(QQuickWindow *window, const QRectF &rect) const {
    const auto *screen = QGuiApplication::screenAt(rect.center().toPoint());
    const auto margins = effectiveFrameMargins(window);
    const QRectF area = screen ? inwardRect(QRectF(screen->availableGeometry()).marginsRemoved(margins)) : clientWorkArea(window);
    // Windows expands undersized requests to the window minimum. Include that
    // size before choosing the origin, or the later expansion escapes an edge.
    const qreal minWidth = window ? qMax(1, window->minimumWidth()) : 1;
    const qreal minHeight = window ? qMax(1, window->minimumHeight()) : 1;
    const qreal width = qBound(qMin(minWidth, area.width()), qreal(qFloor(rect.width())), area.width());
    const qreal height = qBound(qMin(minHeight, area.height()), qreal(qFloor(rect.height())), area.height());
    return QRectF(qBound(area.left(), qreal(qRound(rect.x())), area.right() - width),
                  qBound(area.top(), qreal(qRound(rect.y())), area.bottom() - height), width, height);
}

void WindowChrome::keepClickable(QQuickItem *item) {
    m_agent->setHitTestVisible(item, true);
}

void WindowChrome::setMini(bool mini) {
    // Mini tự kéo ở vùng trống, không nhận nhấp đúp phóng to hay ba nút hệ thống của dải tiêu đề ẩn.
    m_agent->setTitleBar(mini ? nullptr : m_titleBar);
}

bool WindowChrome::cursorInside(QQuickItem *item) const {
    if (!item || !item->window())
        return false;
    return QRectF(item->mapToGlobal(QPointF(0, 0)), item->size()).contains(QCursor::pos());
}
