#pragma once
#include <QObject>
#include <QImage>
#include <QQuickWindow>

// Test-only raw window readback. QtTest's item crop loses physical coordinates
// with the software renderer at fractional DPR; never capture a desktop surface.
class G2RasterCapture : public QObject {
    Q_OBJECT
    Q_PROPERTY(int width READ width)
    Q_PROPERTY(int height READ height)
    QImage m_image;
public:
    using QObject::QObject;
    int width() const { return m_image.width(); }
    int height() const { return m_image.height(); }
    Q_INVOKABLE QObject *capture(QQuickWindow *window) {
        m_image = window ? window->grabWindow() : QImage();
        return this;
    }
    Q_INVOKABLE QColor pixel(int x, int y) const { return m_image.pixelColor(x, y); }
    Q_INVOKABLE bool save(const QString &path) const { return m_image.save(path); }
};
