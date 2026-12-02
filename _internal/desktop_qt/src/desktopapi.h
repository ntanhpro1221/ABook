#pragma once
#include <QObject>
#include <QJSValue>
#include <QVariantList>
#include <QNetworkAccessManager>
#include <QHash>
#include <QPointer>
#include <QImage>
#include <QQueue>
#include <memory>
#include <functional>
#include <QtQml/qqmlregistration.h>

// JSON boundary shared by Settings and the book dialogs. Uses the existing host,
// including its session header; arrays and null remain arrays and null.
class DesktopApi : public QObject {
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON
    Q_PROPERTY(QString thirdParty READ thirdParty CONSTANT)
    Q_PROPERTY(int activeIo READ activeIo NOTIFY ioJobsChanged)
    Q_PROPERTY(int pendingIo READ pendingIo NOTIFY ioJobsChanged)
public:
    explicit DesktopApi(QObject *parent = nullptr);
    ~DesktopApi() override;
    Q_INVOKABLE int request(const QString &method, const QString &path, const QJSValue &body, const QJSValue &done);
    Q_INVOKABLE void cancel(int id);
    Q_INVOKABLE QString imageData(const QUrl &file) const;
    /// Ảnh đang nằm trong bộ nhớ tạm (Ctrl+V trên trang sách): data URL PNG như `imageData`, "" khi không có ảnh.
    Q_INVOKABLE QString clipboardImage() const;
    Q_INVOKABLE QString localPath(const QUrl &file) const;
    // Called only when opening a picker, never while loading a project record.
    Q_INVOKABLE QUrl pickerFolder(const QString &hint) const;
    /// Studio ở máy khác (trình tạo sách): file lẻ hay cả thư mục chương người dùng chọn ở máy này, kể theo cách trình duyệt kể (name, size, path = "Truyện/Tập 1/001.txt"
    /// khi từ thư mục, "" khi file lẻ; local = đường thật) - tới tầng thư mục con thứ hai như `walk` của studio/upload.ts. `fileBase64` đọc nguyên byte để gửi lên.
    Q_INVOKABLE QVariantList sourceFiles(const QStringList &paths) const;
    Q_INVOKABLE QString fileBase64(const QString &local) const;
    // IO-v1.1: explicit owner guards a QML closure independently of its engine.
    // Omit owner only for engine-scoped callbacks. Every result is queued on GUI.
    Q_INVOKABLE int imageDataAsync(const QUrl &file, const QJSValue &done, QObject *owner = nullptr);
    Q_INVOKABLE int fileBase64Async(const QString &local, const QJSValue &done, QObject *owner = nullptr);
    Q_INVOKABLE int clipboardImageAsync(const QJSValue &done, QObject *owner = nullptr);
    Q_INVOKABLE void cancelIo(int id);
    int activeIo() const;
    int pendingIo() const;
    Q_INVOKABLE QUrl mediaUrl(const QString &path) const;
    Q_INVOKABLE void refreshLibrary();
    Q_INVOKABLE void preview(const QString &path);
    Q_INVOKABLE void previewFrom(const QString &path, double startSeconds);    // một đoạn của file dài (câu trong file chương): bắt đầu từ giây `startSeconds`
    Q_INVOKABLE void stopPreview();
    Q_INVOKABLE void pausePreview();
    Q_INVOKABLE void resumePreview();
    Q_INVOKABLE void seekPreview(double seconds);
    Q_INVOKABLE void previewVolume(double volume);
    Q_INVOKABLE double previewPosition() const;
    Q_INVOKABLE double previewDuration() const;
    static void setPreviewOut(class AudioOut *out);
    QString thirdParty() const;
signals:
    void ioJobsChanged();
    void requestStarted(int id);
    void requestFinished(int id, int status);
    /// Nghe thử (câu mẫu của nhân vật, giọng): clip bắt đầu ra tiếng / hết / không phát được. Cùng ba mốc của thẻ audio trong clip.tsx.
    void previewStarted();
    void previewBuffering(bool loading);
    void previewEnded();
    void previewFailed(const QString &reason);
private:
    struct IoJob;
    struct IoExecutor;
    static IoExecutor &executor();
    int submitIo(int kind, const QString &path, const QJSValue &done, QObject *owner);
    int admitIo(const std::shared_ptr<IoJob> &job);
    int serializeIo(const QVariant &body, std::function<void(QByteArray, QString)> done);
    static void startIo();
    void finishIo(const std::shared_ptr<IoJob> &job, QString data, QString error, QByteArray bytes = {});
    int m_ioNext = 0;
    QHash<int, std::shared_ptr<IoJob>> m_ioJobs;
    QHash<int, int> m_requestIo;
    QNetworkAccessManager m_net;
    int m_next = 0;
    QHash<int, QPointer<class HostCall>> m_pending;
};
