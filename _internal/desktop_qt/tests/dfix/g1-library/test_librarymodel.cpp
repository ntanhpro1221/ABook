#include "librarymodel.h"
#include <QtTest>

class LibraryModelTests : public QObject {
    Q_OBJECT
private slots:
    void unchangedPollDoesNotInvalidateSnapshot() {
        LibraryModel model;
        const QJsonArray books{QJsonObject{{"id", "a"}, {"title", "First"}},
                               QJsonObject{{"id", "b"}, {"title", "Second"}}};
        model.setBooks(books);
        QSignalSpy revision(&model, &LibraryModel::revisionChanged);
        QSignalSpy changed(&model, &QAbstractItemModel::dataChanged);
        model.setError(QStringLiteral("Temporary failure"));
        model.setBooks(books);
        QCOMPARE(revision.count(), 0);
        QCOMPARE(changed.count(), 0);
        QVERIFY(model.error().isEmpty());
    }
    void metadataDeltaUpdatesOnlyItsRow() {
        LibraryModel model;
        QJsonArray books{QJsonObject{{"id", "a"}, {"title", "First"}},
                         QJsonObject{{"id", "b"}, {"title", "Second"}}};
        model.setBooks(books);
        QSignalSpy revision(&model, &LibraryModel::revisionChanged);
        QSignalSpy changed(&model, &QAbstractItemModel::dataChanged);
        QSignalSpy reset(&model, &QAbstractItemModel::modelReset);
        books[1] = QJsonObject{{"id", "b"}, {"title", "Renamed"}};
        model.setBooks(books);
        QCOMPARE(revision.count(), 1);
        QCOMPARE(changed.count(), 1);
        QCOMPARE(reset.count(), 0);
        QCOMPARE(model.changedRows(), QVariantList{1});
        QCOMPARE(model.book(1).value(QStringLiteral("title")).toString(), QStringLiteral("Renamed"));
        books.removeAt(0);
        model.setBooks(books);
        QCOMPARE(model.rowCount(), 1);
        QCOMPARE(model.changedRows(), QVariantList{0});
        QCOMPARE(reset.count(), 1);
    }
};
QTEST_GUILESS_MAIN(LibraryModelTests)
#include "test_librarymodel.moc"
