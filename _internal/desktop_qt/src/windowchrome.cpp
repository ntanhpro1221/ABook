#include "windowchrome.h"

#include <QWKQuick/quickwindowagent.h>

#include <QCursor>
#include <QQuickItem>
#include <QRectF>
#include <QGuiApplication>
#include <QScreen>

WindowChrome::WindowChrome(QObject *parent) : QObject(parent), m_agent(new QWK::QuickWindowAgent(this)) {}

bool WindowChrome::attach(QQuickWindow *window, QQuickItem *titleBar, QQuickItem *minimize, QQuickItem *maximize, QQuickItem *close) {
    if (!m_agent->setup(window))
        return false;
    m_agent->setTitleBar(titleBar);
    m_titleBar = titleBar;
    m_agent->setSystemButton(QWK::WindowAgentBase::Minimize, minimize);
    m_agent->setSystemButton(QWK::WindowAgentBase::Maximize, maximize);
    m_agent->setSystemButton(QWK::WindowAgentBase::Close, close);
    connect(window, &QWindow::screenChanged, this, &WindowChrome::workAreaChanged);
    for (auto *screen : QGuiApplication::screens())
        connect(screen, &QScreen::availableGeometryChanged, this, &WindowChrome::workAreaChanged);
    return true;
}

QRectF WindowChrome::clientWorkArea(QQuickWindow *window) const {
    const auto *screen = window && window->screen() ? window->screen() : QGuiApplication::primaryScreen();
    const QRectF area = screen ? screen->availableGeometry() : QRect(0, 0, 1280, 800);
    return window ? area.marginsRemoved(QMarginsF(window->frameMargins())) : area;
}

QRectF WindowChrome::fitRect(QQuickWindow *window, const QRectF &rect) const {
    const auto *screen = QGuiApplication::screenAt(rect.center().toPoint());
    const auto margins = window ? QMarginsF(window->frameMargins()) : QMarginsF();
    const QRectF area = screen ? QRectF(screen->availableGeometry()).marginsRemoved(margins) : clientWorkArea(window);
    const qreal width = qBound(qreal(1), rect.width(), qMax(qreal(1), area.width()));
    const qreal height = qBound(qreal(1), rect.height(), qMax(qreal(1), area.height()));
    return QRectF(qBound(area.left(), rect.x(), area.right() - width),
                  qBound(area.top(), rect.y(), area.bottom() - height), width, height);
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
