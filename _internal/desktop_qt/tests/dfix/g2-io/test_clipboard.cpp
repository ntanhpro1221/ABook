#include "desktopapi.h"
#include "backend.h"
#include <QtTest>
#include <QGuiApplication>
#include <QClipboard>
#include <QQmlComponent>
#include <QQmlEngine>
#include <QImage>
Backend::Endpoint Backend::endpoint() { return {}; }
Backend *Backend::instance() { return nullptr; }
void Backend::refreshLibrary() {}

class G2ClipboardTests : public QObject {
    Q_OBJECT
private slots:
    void snapshotSurvivesReplacementAndScalesOffGui() {
        QQmlEngine engine;
        qmlRegisterType<DesktopApi>("ClipboardFixture", 1, 0, "DesktopApi");
        QQmlComponent component(&engine);
        component.setData("import QtQml\nimport ClipboardFixture 1.0\nQtObject { property DesktopApi api: DesktopApi {} }", QUrl());
        std::unique_ptr<QObject> owner(component.create()); QVERIFY(owner);
        auto *api = qobject_cast<DesktopApi *>(owner->property("api").value<QObject *>()); QVERIFY(api);
        QImage image(3200, 2400, QImage::Format_RGB32); image.fill(Qt::darkCyan);
        QGuiApplication::clipboard()->setImage(image);
        const QString expected = api->clipboardImage();
        engine.evaluate(QStringLiteral("var result = null; var count = 0;"));
        api->clipboardImageAsync(engine.evaluate(QStringLiteral("(function(r) { result=r; count++; })")), this);
        QGuiApplication::clipboard()->clear();
        QCOMPARE(engine.evaluate(QStringLiteral("count")).toInt(), 0);
        QTRY_COMPARE(engine.evaluate(QStringLiteral("count")).toInt(), 1);
        QVERIFY(engine.evaluate(QStringLiteral("result.ok")).toBool());
        QCOMPARE(engine.evaluate(QStringLiteral("result.data")).toString(), expected);
        QCOMPARE(api->activeIo(), 0); QCOMPARE(api->pendingIo(), 0);
    }
};
int main(int argc, char **argv) {
    // Never access the user's native clipboard, even if this target is mislaunched.
    if (qgetenv("QT_QPA_PLATFORM") != "offscreen") return 2;
    QGuiApplication app(argc, argv);
    G2ClipboardTests test;
    return QTest::qExec(&test, argc, argv);
}
#include "test_clipboard.moc"
