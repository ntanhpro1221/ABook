#pragma once

#include <QPointer>
#include <QQuickItem>
#include <QQuickWindow>
#include <QScopedValueRollback>
#include <QtQml/qqmlregistration.h>
#include <QtQml/private/qqmlcontextdata_p.h>
#include <QtQml/private/qqmldata_p.h>

// Floating layers keep their QObject owner at the declaration while their
// visual parent is the window root. Observe native ancestry, including an
// ancestor that only joins a window after this layer completes incubation.
class WindowLayerHost : public QQuickItem {
    Q_OBJECT
    QML_ELEMENT
    Q_PROPERTY(QQuickItem *scene READ scene NOTIFY sceneChanged)
    Q_PROPERTY(QQuickItem *owner READ owner NOTIFY ownerChanged)
    Q_PROPERTY(bool windowLayer READ windowLayer CONSTANT)
public:
    explicit WindowLayerHost(QQuickItem *parent = nullptr) : QQuickItem(parent) {
        setFlag(ItemIsFocusScope);
        connect(this, &QQuickItem::parentChanged, this, [this](QQuickItem *parent) {
            if (!m_hosting && !m_owner && parent && !m_ownerGone) rememberOwner(parent);
            refresh();
        });
        connect(this, &QQuickItem::windowChanged, this, &WindowLayerHost::refresh);
    }
    ~WindowLayerHost() override { m_disposing = true; }
    QQuickItem *scene() const { return m_scene; }
    QQuickItem *owner() const { return m_owner; }
    bool windowLayer() const { return true; }
signals:
    void sceneChanged();
    void ownerChanged();
protected:
    void componentComplete() override {
        QQuickItem::componentComplete();
        m_complete = true;
        if (!m_owner && parentItem()) rememberOwner(parentItem());
        refresh();
    }
private:
    bool contextAlive() const {
        const auto *data = QQmlData::get(this);
        if (!data || QQmlData::wasDeleted(this)) return false;
        const auto context = data->ownContext ? data->ownContext : QQmlRefPointer<QQmlContextData>(data->context);
        return context && context->isValid();
    }
    void rememberOwner(QQuickItem *item) {
        m_owner = item;
        connect(item, &QObject::destroyed, this, [this] {
            m_ownerGone = true; m_owner = nullptr; emit ownerChanged();
        });
        emit ownerChanged();
    }
    void watchAncestry() {
        for (const auto &connection : m_connections) disconnect(connection);
        m_connections.clear();
        for (auto *item = parentItem(); item; item = item->parentItem()) {
            m_connections.append(connect(item, &QQuickItem::parentChanged, this, &WindowLayerHost::refresh));
            m_connections.append(connect(item, &QQuickItem::windowChanged, this, &WindowLayerHost::refresh));
        }
    }
    void refresh() {
        if (!m_complete || m_disposing || m_ownerGone || m_hosting || !contextAlive()) return;
        QScopedValueRollback<bool> guard(m_hosting, true);
        QQuickWindow *window = this->window();
        for (auto *item = parentItem(); !window && item; item = item->parentItem()) window = item->window();
        auto *host = window ? window->contentItem() : nullptr;
        if (host && parentItem() != host) setParentItem(host);
        watchAncestry();
        if (m_scene != host) { m_scene = host; emit sceneChanged(); }
    }
    QPointer<QQuickItem> m_scene, m_owner;
    QList<QMetaObject::Connection> m_connections;
    bool m_complete = false, m_disposing = false, m_ownerGone = false, m_hosting = false;
};
