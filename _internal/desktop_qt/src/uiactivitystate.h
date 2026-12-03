#pragma once

#include <QPointer>
#include <QQuickItem>
#include <QQuickWindow>
#include <QQmlParserStatus>
#include <QtQml/qqmlregistration.h>

// Native storage survives target guard notifications during asynchronous QML
// teardown. A QML object property can lose its MemberData before those arrive.
class UiActivityState : public QObject, public QQmlParserStatus {
    Q_OBJECT
    QML_ELEMENT
    Q_INTERFACES(QQmlParserStatus)
    Q_PROPERTY(QQuickItem *target READ target WRITE setTarget NOTIFY targetChanged)
    Q_PROPERTY(bool wanted READ wanted WRITE setWanted NOTIFY wantedChanged)
    Q_PROPERTY(bool still READ still WRITE setStill NOTIFY stillChanged)
    Q_PROPERTY(bool ready READ ready NOTIFY readyChanged)
    Q_PROPERTY(bool exposed READ exposed NOTIFY exposedChanged)
    Q_PROPERTY(bool running READ running NOTIFY runningChanged)
public:
    using QObject::QObject;
    QQuickItem *target() const { return m_target; }
    bool wanted() const { return m_wanted; }
    bool still() const { return m_still; }
    bool ready() const { return m_ready; }
    bool exposed() const { return m_exposed; }
    bool running() const { return m_running; }
    void classBegin() override {}
    void componentComplete() override { m_ready = true; emit readyChanged(); }
    void setTarget(QQuickItem *value) {
        if (m_target == value) return;
        m_target = value; observe(); emit targetChanged();
    }
    void setWanted(bool value) {
        if (m_wanted == value) return;
        m_wanted = value; emit wantedChanged(); update();
    }
    void setStill(bool value) {
        if (m_still == value) return;
        m_still = value; emit stillChanged(); update();
    }
signals:
    void targetChanged();
    void wantedChanged();
    void stillChanged();
    void readyChanged();
    void exposedChanged();
    void runningChanged();
    void resumed();
private:
    void observe() {
        for (const auto &connection : m_connections) disconnect(connection);
        m_connections.clear();
        for (auto *item = m_target.data(); item; item = item->parentItem()) {
            m_connections.append(connect(item, &QQuickItem::visibleChanged, this, &UiActivityState::update));
            m_connections.append(connect(item, &QQuickItem::opacityChanged, this, &UiActivityState::update));
            m_connections.append(connect(item, &QQuickItem::parentChanged, this, &UiActivityState::observe));
        }
        if (m_target) {
            m_connections.append(connect(m_target, &QQuickItem::windowChanged, this, &UiActivityState::observe));
            m_connections.append(connect(m_target, &QObject::destroyed, this, [this] {
                m_target = nullptr; observe(); emit targetChanged();
            }));
            if (auto *window = m_target->window())
                m_connections.append(connect(window, &QWindow::visibilityChanged, this, &UiActivityState::update));
        }
        update();
    }
    void update() {
        bool exposed = m_target != nullptr;
        for (auto *item = m_target.data(); item; item = item->parentItem())
            exposed = exposed && item->isVisible() && item->opacity() > 0;
        if (m_exposed != exposed) { m_exposed = exposed; emit exposedChanged(); }
        const auto *window = m_target ? m_target->window() : nullptr;
        const bool running = m_wanted && !m_still && m_exposed && window
            && window->visibility() != QWindow::Minimized && window->visibility() != QWindow::Hidden;
        if (m_running != running) {
            m_running = running; emit runningChanged();
            if (m_ready && m_running) emit resumed();
        }
    }
    QPointer<QQuickItem> m_target;
    QList<QMetaObject::Connection> m_connections;
    bool m_wanted = true, m_still = false, m_ready = false, m_exposed = false, m_running = false;
};
