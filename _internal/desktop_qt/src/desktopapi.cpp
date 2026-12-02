#include "uistrings.generated.h"
#include "desktopapi.h"
#include "backend.h"
#include "hostcall.h"
#include "audioout.h"
#include <QBuffer>
#include <QClipboard>
#include <QCoreApplication>
#include <QGuiApplication>
#include <QImage>
#include <QMimeData>
#include <QDir>
#include <QFileInfo>
#include <QFile>
#include <QImageReader>
#include <QJsonDocument>
#include <QJsonArray>
#include <QJsonObject>
#include <QJsonValue>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QQmlEngine>
#include <QPointer>
#include <QThreadPool>
#include <QTimer>
#include <atomic>

namespace {
AudioOut *sampleOut = nullptr;
DesktopApi *live = nullptr;     // bản đang chạy của QML (singleton): bộ phát nghe thử có trước nó
}
DesktopApi::DesktopApi(QObject *parent) : QObject(parent) { live = this; }
DesktopApi::~DesktopApi() {
    for (const auto &jobId : m_ioJobs.keys()) cancelIo(jobId);
    if (live == this) live = nullptr;
}
void DesktopApi::setPreviewOut(AudioOut *out) {
    sampleOut = out;
    if (!out) return;
    QObject::connect(out, &AudioOut::playingChanged, out, [](bool on) { if (on && live) emit live->previewStarted(); });
    QObject::connect(out, &AudioOut::buffering, out, [](bool loading) { if (live) emit live->previewBuffering(loading); });
    QObject::connect(out, &AudioOut::ended, out, [] { if (live) emit live->previewEnded(); });
    QObject::connect(out, &AudioOut::failed, out, [](const QString &reason) { if (live) emit live->previewFailed(reason); });
}
void DesktopApi::preview(const QString &path) { previewFrom(path, 0); }
void DesktopApi::previewFrom(const QString &path, double startSeconds) { if (sampleOut) { sampleOut->stop(); sampleOut->load(mediaUrl(path), startSeconds); sampleOut->play(); } }
void DesktopApi::pausePreview() { if (sampleOut) sampleOut->pause(); }
void DesktopApi::resumePreview() { if (sampleOut) sampleOut->play(); }
void DesktopApi::seekPreview(double seconds) { if (sampleOut) sampleOut->seek(qMax(0.0, seconds)); }
void DesktopApi::previewVolume(double volume) { if (sampleOut) sampleOut->setVolume(qBound(0.0, volume, 1.0)); }
double DesktopApi::previewPosition() const { return sampleOut ? sampleOut->position() : 0; }
double DesktopApi::previewDuration() const { return sampleOut ? sampleOut->duration() : 0; }
void DesktopApi::stopPreview() { if (sampleOut) sampleOut->stop(); }
QString DesktopApi::thirdParty() const {
    QFile file(QStringLiteral(":/legal/THIRD_PARTY.md"));
    if (!file.open(QIODevice::ReadOnly)) return {};
    QStringList shown;
    bool skip = false;
    for (const auto &line : QString::fromUtf8(file.readAll()).split(QLatin1Char('\n'))) {
        if (line.startsWith(QStringLiteral("## "))) skip = line.contains(UiStrings::s_ghi_chu_cho_nguoi_bao_tri_c8670b77);
        if (!skip && !line.startsWith(QStringLiteral("# "))) shown.append(line);
    }
    return shown.join(QLatin1Char('\n'));
}
void DesktopApi::cancel(int id) {
    if (const int io = m_requestIo.take(id)) {
        cancelIo(io);
        emit requestFinished(id, 0);
        return;
    }
    if (const QPointer<HostCall> call = m_pending.take(id)) {
        call->abort();
        emit requestFinished(id, 0);
    }
}
int DesktopApi::request(const QString &method, const QString &path, const QJSValue &body, const QJSValue &done) {
    const auto endpoint = Backend::endpoint();
    if (!path.startsWith(QStringLiteral("/api/")) || !endpoint.port) {
        QJSValue callback = done;
        callback.call({QJSValue(0), QJSValue(QJSValue::NullValue)});
        return 0;
    }
    QNetworkRequest request(QUrl(QStringLiteral("http://127.0.0.1:%1%2").arg(endpoint.port).arg(path)));
    request.setRawHeader("X-Ebook-Token", endpoint.token);
    request.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
    const bool hasBody = !body.isNull() && !body.isUndefined();
    const QVariant snapshot = hasBody ? body.toVariant() : QVariant();
    const int id = ++m_next;
    emit requestStarted(id);
    const QPointer<QJSEngine> engine = qjsEngine(this);
    const auto send = [this, id, engine, done, request, method](const QByteArray &bytes) {
        // Wait limit by path (HostWait): a voice try waits like the player's clip, not 30 s.
        m_pending.insert(id, HostCall::send(&m_net, request, method.toLatin1(), bytes, [this, id, engine, done](int status, const QByteArray &answer, bool) {
            m_pending.remove(id);
            emit requestFinished(id, status);
            if (!engine || !done.isCallable()) return;
            QJSValue callback = done;
            const auto document = QJsonDocument::fromJson(answer);
            // QJsonValue preserves arrays and null at the JavaScript boundary.
            const QJsonValue data = document.isArray() ? QJsonValue(document.array()) : document.isObject() ? QJsonValue(document.object()) : QJsonValue();
            callback.call({QJSValue(status), engine->toScriptValue(data)});
        }, this));
    };
    // Source and image uploads carry a large base64 string. Preserve the JSON body,
    // route and request lifetime, but serialize it on the same bounded IO executor.
    const auto fields = snapshot.toMap();
    if (fields.value(QStringLiteral("data")).toString().size() > 1024 * 1024
        || fields.value(QStringLiteral("image")).toString().size() > 1024 * 1024) {
        m_requestIo.insert(id, serializeIo(snapshot, [this, id, engine, done, send](QByteArray bytes, QString error) {
            if (!m_requestIo.remove(id)) return; // cancelled before send
            if (error.isEmpty()) { send(bytes); return; }
            emit requestFinished(id, 0);
            if (engine && done.isCallable()) { auto callback = done; callback.call({QJSValue(0), QJSValue(QJSValue::NullValue)}); }
        }));
    } else {
        send(hasBody ? QJsonDocument::fromVariant(snapshot).toJson(QJsonDocument::Compact) : QByteArray());
    }
    return id;
}
QString DesktopApi::localPath(const QUrl &file) const { return file.isLocalFile() ? file.toLocalFile() : QString(); }
QUrl DesktopApi::pickerFolder(const QString &hint) const {
    const QString path = QDir::fromNativeSeparators(hint);
    if (path.isEmpty() || path.startsWith(QStringLiteral("//")) || !QDir::isAbsolutePath(path)) return {};
    return QFileInfo(path).isDir() ? QUrl::fromLocalFile(path) : QUrl();
}
namespace {
void collect(const QFileInfo &entry, const QString &relative, int depth, QVariantList &out) {
    if (entry.isFile()) {
        QVariantMap file;
        file[QStringLiteral("name")] = entry.fileName();
        file[QStringLiteral("size")] = static_cast<double>(entry.size());
        file[QStringLiteral("path")] = relative;
        file[QStringLiteral("local")] = entry.absoluteFilePath();
        out.append(file);
        return;
    }
    if (!entry.isDir() || depth >= 2) return;      // sâu hơn hai tầng thư mục thì trình tạo sách không lấy
    const auto children = QDir(entry.absoluteFilePath()).entryInfoList(QDir::Files | QDir::Dirs | QDir::NoDotAndDotDot, QDir::Name);
    for (const QFileInfo &child : children) collect(child, relative + QLatin1Char('/') + child.fileName(), depth + 1, out);
}
}
QVariantList DesktopApi::sourceFiles(const QStringList &paths) const {
    QVariantList out;
    for (const QString &path : paths) {
        const QFileInfo info(path);
        if (info.isDir()) collect(info, info.fileName(), 0, out);
        else if (info.isFile()) collect(info, QString(), 0, out);
    }
    return out;
}
QString DesktopApi::fileBase64(const QString &local) const {
    QFile file(local);
    if (!file.open(QIODevice::ReadOnly)) return {};
    return QString::fromLatin1(file.readAll().toBase64());
}
namespace {
// Ảnh -> data URL PNG (cạnh dài tối đa 1600, máy chủ còn thu nhỏ thêm); dùng chung cho file và bộ nhớ tạm
QString pngDataUrl(const QImage &image) {
    if (image.isNull()) return {};
    QByteArray bytes;
    QBuffer buffer(&bytes);
    buffer.open(QIODevice::WriteOnly);
    if (!image.save(&buffer, "PNG")) return {};
    return QStringLiteral("data:image/png;base64,") + QString::fromLatin1(bytes.toBase64());
}
}
static QString readImageData(const QUrl &file) {
    if (!file.isLocalFile()) return {};
    QImageReader reader(file.toLocalFile());
    // Send the source bytes to the shared host normalizer. A compliant JPEG
    // must survive file selection without a PNG round trip.
    const QByteArray format = reader.format().toLower();
    QFile source(file.toLocalFile());
    if (format == "jpeg"
        && source.size() <= 16 * 1024 * 1024 && source.open(QIODevice::ReadOnly)) {
        return QStringLiteral("data:image/%1;base64,%2").arg(QString::fromLatin1(format),
                    QString::fromLatin1(source.readAll().toBase64()));
    }
    reader.setAutoTransform(true);
    const QSize size = reader.size();
    if (size.width() > 1600 || size.height() > 1600) reader.setScaledSize(size.scaled(1600, 1600, Qt::KeepAspectRatio));
    return pngDataUrl(reader.read());
}
QString DesktopApi::imageData(const QUrl &file) const { return readImageData(file); }

struct DesktopApi::IoJob {
    int id = 0;
    int kind = 0; // 0: image file, 1: source file, 2: clipboard snapshot
    QString path;
    QImage image;
    QJSValue done;
    QPointer<QJSEngine> engine;
    QPointer<QObject> owner;
    bool hasOwner = false;
    bool started = false;
    QMetaObject::Connection ownerConnection;
    std::shared_ptr<std::atomic_bool> cancelled = std::make_shared<std::atomic_bool>(false);
    QVariant body;
    std::function<void(QByteArray, QString)> serialized;
};
struct DesktopApi::IoExecutor {
    int active = 0;
    QQueue<QPair<QPointer<DesktopApi>, int>> pending;
};
DesktopApi::IoExecutor &DesktopApi::executor() {
    static auto *state = new IoExecutor;
    return *state;
}
int DesktopApi::activeIo() const { return executor().active; }
int DesktopApi::pendingIo() const { return executor().pending.size(); }

int DesktopApi::imageDataAsync(const QUrl &file, const QJSValue &done, QObject *owner) {
    return submitIo(0, file.isLocalFile() ? file.toLocalFile() : QString(), done, owner);
}
int DesktopApi::fileBase64Async(const QString &local, const QJSValue &done, QObject *owner) {
    return submitIo(1, local, done, owner);
}
int DesktopApi::clipboardImageAsync(const QJSValue &done, QObject *owner) {
    return submitIo(2, {}, done, owner);
}
int DesktopApi::submitIo(int kind, const QString &path, const QJSValue &done, QObject *owner) {
    auto job = std::make_shared<IoJob>();
    job->id = ++m_ioNext;
    job->kind = kind;
    job->path = path;
    job->done = done;
    job->engine = qjsEngine(this);
    job->owner = owner;
    job->hasOwner = owner != nullptr;
    return admitIo(job);
}
int DesktopApi::serializeIo(const QVariant &body, std::function<void(QByteArray, QString)> done) {
    auto job = std::make_shared<IoJob>();
    job->id = ++m_ioNext;
    job->kind = 3;
    job->body = body;
    job->serialized = std::move(done);
    return admitIo(job);
}
int DesktopApi::admitIo(const std::shared_ptr<IoJob> &job) {
    auto &state = executor();
    if (state.active == 2 && (state.pending.size() == 2 || job->kind == 2)) {
        QTimer::singleShot(0, this, [this, job] { finishIo(job, {}, QStringLiteral("busy")); });
        return job->id;
    }
    m_ioJobs.insert(job->id, job);
    if (job->owner) job->ownerConnection = connect(job->owner, &QObject::destroyed, this, [this, id = job->id] { cancelIo(id); });
    if (job->kind == 2 && qobject_cast<QGuiApplication *>(QCoreApplication::instance())) {
        // QImage is implicitly shared; scaling and encoding happen only on worker.
        const auto *clipboard = QGuiApplication::clipboard();
        if (clipboard && clipboard->mimeData() && clipboard->mimeData()->hasImage())
            job->image = qvariant_cast<QImage>(clipboard->mimeData()->imageData());
    }
    state.pending.enqueue({this, job->id});
    const QPointer<DesktopApi> alive(this);
    startIo();
    if (alive) emit ioJobsChanged();
    return job->id;
}
void DesktopApi::cancelIo(int id) {
    const auto job = m_ioJobs.value(id);
    if (!job || job->cancelled->exchange(true)) return;
    // A running codec retains its slot until it really exits. Pending jobs hold no file bytes.
    if (!job->started) {
        executor().pending.removeIf([this, id](const auto &entry) { return entry.first == this && entry.second == id; });
        QTimer::singleShot(0, this, [this, job] { finishIo(job, {}, QStringLiteral("cancelled")); });
        emit ioJobsChanged();
    }
}
void DesktopApi::startIo() {
    // Process-lifetime executor: destroying a page/API never waits for an image codec on GUI.
    static QThreadPool *pool = [] { auto *p = new QThreadPool; p->setMaxThreadCount(2); return p; }();
    auto &state = executor();
    while (state.active < 2 && !state.pending.isEmpty()) {
        const auto entry = state.pending.dequeue();
        const QPointer<DesktopApi> guard = entry.first;
        if (!guard) continue;
        const auto job = guard->m_ioJobs.value(entry.second);
        if (!job) continue;
        job->started = true;
        ++state.active;
        const int id = job->id, kind = job->kind;
        const QString path = job->path;
        const QImage snapshot = job->image;
        const QVariant body = job->body;
        const auto cancelled = job->cancelled;
        job->image = {};
        emit guard->ioJobsChanged();
        // Only value data crosses threads. The GUI-only job (including QJSValue)
        // is neither accessed nor retained by a worker, even after API destruction.
        pool->start([id, kind, path, snapshot, body, cancelled, guard] {
            QString data, error;
            QByteArray encoded;
            if (!cancelled->load()) {
                if (kind == 1) {
                    QFile file(path);
                    if (!file.exists()) error = QStringLiteral("notFound");
                    else if (!file.open(QIODevice::ReadOnly)) error = QStringLiteral("readFailed");
                    else {
                        const qint64 size = file.size();
                        const auto modified = QFileInfo(file).lastModified();
                        if (size > 40 * 1024 * 1024) error = QStringLiteral("fileTooBig");
                        else {
                            data.reserve(((size + 2) / 3) * 4);
                            qint64 read = 0;
                            // Full blocks are divisible by three; only the final block is padded.
                            while (read < size && !cancelled->load()) {
                                const auto bytes = file.read(qMin<qint64>(192 * 1024, size - read));
                                if (bytes.isEmpty()) { error = QStringLiteral("readFailed"); break; }
                                read += bytes.size();
                                data += QString::fromLatin1(bytes.toBase64());
                            }
                            if (!cancelled->load() && (file.error() != QFileDevice::NoError || read != size)) error = QStringLiteral("readFailed");
                            if (file.size() != size || QFileInfo(file).lastModified() != modified) error = QStringLiteral("sourceChanged");
                        }
                    }
                } else if (kind == 0) {
                    if (path.isEmpty()) error = QStringLiteral("notLocal");
                    else if (!QFileInfo::exists(path)) error = QStringLiteral("notFound");
                    else {
                        data = readImageData(QUrl::fromLocalFile(path));
                        if (data.isEmpty()) error = QStringLiteral("decodeFailed");
                    }
                } else if (kind == 3) {
                    QVariantMap fields = body.toMap();
                    const QString key = fields.value(QStringLiteral("data")).toString().size() > 1024 * 1024 ? QStringLiteral("data") : QStringLiteral("image");
                    const QVariant payload = fields.take(key);
                    const QString text = payload.toString();
                    bool plain = body.metaType() == QMetaType::fromType<QVariantMap>()
                        && payload.metaType() == QMetaType::fromType<QString>();
                    for (const QChar c : text) {
                        if (c.unicode() < 0x20 || c.unicode() > 0x7f || c == QLatin1Char('"') || c == QLatin1Char('\\')) { plain = false; break; }
                    }
                    if (plain) {
                        // Base64 needs no JSON escaping. Avoid QJsonDocument's
                        // additional full-size string representation and reserve.
                        const auto rest = QJsonDocument::fromVariant(fields).toJson(QJsonDocument::Compact);
                        encoded.reserve(text.size() + rest.size() + key.size() + 10);
                        encoded.append("{\""); encoded.append(key.toLatin1()); encoded.append("\":\"");
                        for (qsizetype at = 0; at < text.size() && !cancelled->load(); at += 192 * 1024)
                            encoded.append(text.mid(at, 192 * 1024).toLatin1());
                        encoded.append('"');
                        if (!fields.isEmpty()) encoded.append(',');
                        encoded.append(rest.constData() + 1, rest.size() - 1);
                    } else {
                        // Preserve general JSON semantics for unusual callers.
                        encoded = QJsonDocument::fromVariant(body).toJson(QJsonDocument::Compact);
                    }
                } else {
                    QImage image = snapshot;
                    if (image.isNull()) error = QStringLiteral("noImage");
                    else {
                        if (image.width() > 1600 || image.height() > 1600) image = image.scaled(1600, 1600, Qt::KeepAspectRatio, Qt::SmoothTransformation);
                        data = pngDataUrl(image);
                        if (data.isEmpty()) error = QStringLiteral("encodeFailed");
                    }
                }
            }
            if (cancelled->load()) { data.clear(); error = QStringLiteral("cancelled"); }
            if (cancelled->load()) encoded.clear();
            QMetaObject::invokeMethod(QCoreApplication::instance(), [guard, id, data = std::move(data), error = std::move(error), encoded = std::move(encoded)]() mutable {
                --executor().active;
                if (guard) {
                    const auto job = guard->m_ioJobs.value(id);
                    if (job) guard->finishIo(job, std::move(data), std::move(error), std::move(encoded));
                }
                startIo();
            }, Qt::QueuedConnection);
        });
    }
}
void DesktopApi::finishIo(const std::shared_ptr<IoJob> &job, QString data, QString error, QByteArray bytes) {
    job->started = false;
    m_ioJobs.remove(job->id);
    QObject::disconnect(job->ownerConnection);
    if (job->cancelled->load()) { data.clear(); error = QStringLiteral("cancelled"); }
    job->image = {};
    const QPointer<DesktopApi> alive(this);
    startIo();
    if (!alive) return;
    emit ioJobsChanged();
    if (!alive) return;
    if (job->serialized) {
        auto callback = std::move(job->serialized);
        job->body.clear();
        callback(std::move(bytes), error);
        return;
    }
    if (job->engine && (!job->hasOwner || job->owner) && job->done.isCallable()) {
        auto result = job->engine->newObject();
        result.setProperty(QStringLiteral("ok"), error.isEmpty());
        result.setProperty(QStringLiteral("data"), error.isEmpty() ? data : QString());
        result.setProperty(QStringLiteral("error"), error);
        auto callback = job->done;
        job->done = {};
        callback.call({result});
    }
    job->done = {};
}
QString DesktopApi::clipboardImage() const {
    if (!qobject_cast<QGuiApplication *>(QCoreApplication::instance())) return {};     // bộ thử không cửa sổ: không có bộ nhớ tạm
    const QClipboard *clipboard = QGuiApplication::clipboard();
    if (!clipboard || !clipboard->mimeData() || !clipboard->mimeData()->hasImage()) return {};
    QImage image = qvariant_cast<QImage>(clipboard->mimeData()->imageData());
    if (image.width() > 1600 || image.height() > 1600) image = image.scaled(1600, 1600, Qt::KeepAspectRatio, Qt::SmoothTransformation);
    return pngDataUrl(image);
}
QUrl DesktopApi::mediaUrl(const QString &path) const {
    if (!path.startsWith(QLatin1Char('/'))) return QUrl(path);
    const auto endpoint = Backend::endpoint();
    return QUrl(QStringLiteral("http://127.0.0.1:%1%2%3t=%4").arg(endpoint.port).arg(path,
        path.contains(QLatin1Char('?')) ? QStringLiteral("&") : QStringLiteral("?"), QString::fromLatin1(QUrl::toPercentEncoding(QString::fromLatin1(endpoint.token)))));
}
void DesktopApi::refreshLibrary() { if (Backend::instance()) Backend::instance()->refreshLibrary(); }
