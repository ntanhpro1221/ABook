package vn.abook.player

import org.junit.rules.ExternalResource
import java.util.concurrent.Executor

/**
 * Persistence logic tests run their real writes in submission order on the test thread. They still verify
 * the bytes on disk, without giving hundreds of fsync calls a wall-clock completion budget. AudioFxIoTest
 * separately verifies that the production writer runs off main and captures an owned snapshot.
 */
class DiskWriteRule : ExternalResource() {
    private var previous: Executor? = null
    private val storeFields = listOf("root", "recordsCache").map { name ->
        Store::class.java.getDeclaredField(name).apply { isAccessible = true }
    }
    private var storeState: List<Any?> = emptyList()
    private val bedtimeFields = listOf("session", "closed", "lastCheckpointMs", "stillRun", "stillSince", "stillRecorded").map { name ->
        Bedtime::class.java.getDeclaredField(name).apply { isAccessible = true }
    }
    private var bedtimeState: List<Any?> = emptyList()

    override fun before() {
        previous = DiskWrites.useExecutorForTests(Executor { it.run() })
        storeState = storeFields.map { it.get(null) }
        bedtimeState = bedtimeFields.map { it.get(null) }
        bedtimeFields.zip(listOf(null, null, 0L, 0, 0L, false)).forEach { (field, value) -> field.set(null, value) }
    }

    fun requireIdle() {
        check(DiskWrites.flush(0)) { "The test leaked a disk write" }
    }

    override fun after() {
        try {
            requireIdle()
        } finally {
            DiskWrites.useExecutorForTests(previous)
            storeFields.zip(storeState).forEach { (field, value) -> field.set(null, value) }
            bedtimeFields.zip(bedtimeState).forEach { (field, value) -> field.set(null, value) }
        }
    }
}
