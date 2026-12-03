// Native geometry contract. Screen geometry notifications are process-local;
// no display mode, DPI setting, input desktop or physical cursor is changed.
#include "windowchrome.h"
#include <QGuiApplication>
#include <QScreen>
#include <QQuickWindow>
#include <QQuickItem>
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonArray>
#include <QtTest>
#include <qpa/qwindowsysteminterface.h>
#define NOMINMAX
#include <windows.h>

class WindowMatrixTests : public QObject {
    Q_OBJECT
private slots:
    void matrix_data() {
        QTest::addColumn<QSize>("physical");
        QTest::addColumn<bool>("dark");
        QTest::addColumn<bool>("offset");
        for (auto size : {QSize(1280,800), QSize(1920,1080), QSize(2560,1440)})
            for (bool dark : {false,true})
                for (bool offset : {false,true})
                    QTest::newRow(qPrintable(QStringLiteral("%1x%2-%3-%4").arg(size.width()).arg(size.height()).arg(dark ? "dark" : "light").arg(offset ? "negative-origin" : "origin"))) << size << dark << offset;
    }
    void matrix() {
        QFETCH(QSize, physical);
        QFETCH(bool, dark);
        QFETCH(bool, offset);
        auto *screen = QGuiApplication::primaryScreen();
        QVERIFY(screen);
        const qreal requested = qEnvironmentVariable("G0_MATRIX_DPR").toDouble();
        qInfo() << "G0_MATRIX_SCALE" << "requested" << requested << "actual" << screen->devicePixelRatio();
        QVERIFY(qAbs(screen->devicePixelRatio() - requested) < .001);
        const QRect original = screen->geometry(), originalAvailable = screen->availableGeometry();
        const QPoint origin = offset ? QPoint(-physical.width(), -physical.height()/2) : QPoint();
        const QRect nativeScreen(origin, physical);
        QRect nativeWork(origin + (offset ? QPoint(48,32) : QPoint()), QSize(physical.width()-(offset ? 48 : 0), physical.height()-48));
        // Qt's Windows platform consumes native pixels and publishes logical
        // work areas. QWindowKit and Win32 remain real throughout this test.
        QWindowSystemInterface::handleScreenGeometryChange(screen, nativeScreen, nativeWork);
        QWindowSystemInterface::flushWindowSystemEvents();
        QQuickWindow window;
        window.setColor(dark ? QColor("#151515") : QColor("#fafafa"));
        QQuickItem title(window.contentItem()), min(&title), max(&title), close(&title);
        title.setSize({1280,40});
        WindowChrome chrome;
        QVERIFY(chrome.attach(&window, &title, &min, &max, &close));
        const auto apply = [&](QRectF desired) {
#ifdef G0_MATRIX_BASELINE
            // Exact desktop-base Main minimum. No frame/work-area fitting API
            // exists in that WindowChrome source. The same requested rectangles
            // and native assertions are retained as a failing control.
            window.setMinimumSize(QSize(960,600));
            window.setGeometry(desired.toAlignedRect());
#else
            const auto area = chrome.clientWorkArea(&window);
            window.setMinimumSize(QSize(qMin(960, qFloor(area.width())), qMin(600, qFloor(area.height()))));
            window.setGeometry(chrome.fitRect(&window, desired).toAlignedRect());
#endif
        };
#ifndef G0_MATRIX_BASELINE
        connect(&chrome, &WindowChrome::workAreaChanged, &window, [&] { apply(window.geometry()); });
#endif
        const auto inspect = [&](const char *operation) {
            const HWND hwnd = reinterpret_cast<HWND>(window.winId());
            RECT outer{}; QVERIFY(GetWindowRect(hwnd, &outer));
            MINMAXINFO track{}; SendMessageW(hwnd, WM_GETMINMAXINFO, 0, reinterpret_cast<LPARAM>(&track));
            QJsonObject value{{"operation",operation},{"physicalWidth",physical.width()},{"physicalHeight",physical.height()},
                {"dpr",window.devicePixelRatio()},{"dark",dark},
                {"win32Dpi",int(GetDpiForWindow(hwnd))},
                {"logicalWork",QJsonArray{screen->availableGeometry().x(),screen->availableGeometry().y(),screen->availableGeometry().width(),screen->availableGeometry().height()}},
                {"nativeWork",QJsonArray{nativeWork.x(),nativeWork.y(),nativeWork.width(),nativeWork.height()}},
                {"outer",QJsonArray{int(outer.left),int(outer.top),int(outer.right-outer.left),int(outer.bottom-outer.top)}},
                {"minTrack",QJsonArray{int(track.ptMinTrackSize.x),int(track.ptMinTrackSize.y)}},
                {"frameMargins",QJsonArray{window.frameMargins().left(),window.frameMargins().top(),window.frameMargins().right(),window.frameMargins().bottom()}}};
            qInfo().noquote() << "G0_WINDOW_MATRIX" << QJsonDocument(value).toJson(QJsonDocument::Compact);
            QVERIFY2(track.ptMinTrackSize.x <= nativeWork.width(), "native minimum track width exceeds the work area");
            QVERIFY2(track.ptMinTrackSize.y <= nativeWork.height(), "native minimum track height exceeds the work area");
            QVERIFY2(outer.left >= nativeWork.left() && outer.top >= nativeWork.top(), "outer origin escapes the work area");
            QVERIFY2(outer.right <= nativeWork.x()+nativeWork.width() && outer.bottom <= nativeWork.y()+nativeWork.height(), "outer edge escapes the work area");
        };
        apply(QRectF(-2000,-2000,1280,800));
        window.show(); QVERIFY(QTest::qWaitForWindowExposed(&window));
        apply(window.geometry()); QCoreApplication::processEvents(); inspect("open");
        apply(QRectF(6000,6000,8000,8000)); QCoreApplication::processEvents(); inspect("oversize-offscreen-restore");
        window.showMinimized(); QTRY_COMPARE(window.visibility(), QWindow::Minimized); window.showNormal(); QVERIFY(QTest::qWaitForWindowExposed(&window));
        apply(QRectF(-900,-900,1280,800)); QCoreApplication::processEvents(); inspect("minimize-restore");
        apply(QRectF(0,0,1,1)); QCoreApplication::processEvents(); inspect("minimum-resize");
        apply(QRectF(0,0,8000,8000));
        nativeWork.setSize(QSize(physical.width()-180,physical.height()-100));
        QWindowSystemInterface::handleScreenGeometryChange(screen,nativeScreen,nativeWork);
        QWindowSystemInterface::flushWindowSystemEvents();
        QCoreApplication::processEvents(); inspect("workarea-shrink-signal");
#ifndef G0_MATRIX_BASELINE
        QSignalSpy changes(&chrome, &WindowChrome::workAreaChanged);
        // Process-local notification wiring, not a claim of physical hotplug.
        QMetaObject::invokeMethod(qGuiApp, "screenAdded", Qt::DirectConnection, Q_ARG(QScreen *, screen));
        QCOMPARE(changes.count(), 1);
        changes.clear();
        QMetaObject::invokeMethod(screen, "availableGeometryChanged", Qt::DirectConnection, Q_ARG(QRect, screen->availableGeometry()));
        QCOMPARE(changes.count(), 1); // no duplicate subscription on screenAdded
        changes.clear();
        QMetaObject::invokeMethod(qGuiApp, "screenRemoved", Qt::DirectConnection, Q_ARG(QScreen *, screen));
        QCOMPARE(changes.count(), 1);
        QCoreApplication::processEvents(); inspect("display-notification-refit");
#endif
        window.hide();
        QWindowSystemInterface::handleScreenGeometryChange(screen,
            QRect(original.topLeft()*requested, original.size()*requested),
            QRect(originalAvailable.topLeft()*requested, originalAvailable.size()*requested));
        QWindowSystemInterface::flushWindowSystemEvents();
    }
};

int main(int argc, char **argv) {
    const auto name = [](HDESK desktop) {
        wchar_t buffer[256]{}; DWORD bytes = 0;
        return desktop && GetUserObjectInformationW(desktop,UOI_NAME,buffer,sizeof(buffer),&bytes) ? QString::fromWCharArray(buffer) : QString();
    };
    const auto requested = qEnvironmentVariable("ABOOK_TEST_DESKTOP");
    const auto desktop = OpenDesktopW(reinterpret_cast<LPCWSTR>(requested.utf16()),0,FALSE,DESKTOP_CREATEWINDOW|DESKTOP_READOBJECTS|DESKTOP_WRITEOBJECTS);
    if (requested.isEmpty() || !desktop || !SetThreadDesktop(desktop)) qFatal("Private matrix desktop selection failed");
    const auto input = OpenInputDesktop(0,FALSE,DESKTOP_READOBJECTS);
    const auto threadName = name(GetThreadDesktop(GetCurrentThreadId())), inputName = name(input);
    if (input) CloseDesktop(input);
    if (threadName.isEmpty() || inputName.isEmpty() || threadName == inputName) qFatal("Private matrix desktop isolation failed");
    qInfo().noquote() << "PRIVATE_DESKTOP_VERIFIED" << threadName << "input_different=true switch_called=false";
    QGuiApplication app(argc,argv);
    WindowMatrixTests tests;
    return QTest::qExec(&tests,argc,argv);
}
#include "window_matrix.moc"
