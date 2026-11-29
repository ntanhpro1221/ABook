package vn.abook.player

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import java.util.concurrent.Executor

class DiskWriteSchedulingTest {
    @get:Rule val diskWrites = DiskWriteRule()

    @Test fun aHeldWriterKeepsOwnedSnapshotsAndCannotLeakIntoAnotherFixture() {
        BookEditsFixtures.useStoreRoot(BookEditsFixtures.tempDir("disk-scheduling"))
        val queue = ArrayDeque<Runnable>()
        val previous = DiskWrites.useExecutorForTests(Executor { queue.addLast(it) })
        try {
            Bedtime.timerSet(30)
            repeat(3) { Bedtime.interaction("event-$it") }
            assertEquals(4, queue.size)
            assertFalse("a deadline cannot complete an unscheduled write", DiskWrites.flush(0))
            assertTrue("the queue has not published any snapshot", Bedtime.all().isEmpty())
            assertThrows(IllegalStateException::class.java) { DiskWrites.useExecutorForTests(null) }

            queue.removeFirst().run()
            val first = Bedtime.all().single().getJSONArray("events")
            assertEquals("the first write owns its original snapshot", 1, first.length())
            assertEquals("timer", first.getJSONObject(0).getString("type"))

            while (queue.isNotEmpty()) queue.removeFirst().run()
            diskWrites.requireIdle()
            val latest = Bedtime.all().single().getJSONArray("events")
            assertEquals(4, latest.length())
            assertEquals("event-2", latest.getJSONObject(latest.length() - 1).getString("action"))
        } finally {
            while (queue.isNotEmpty()) queue.removeFirst().run()
            DiskWrites.useExecutorForTests(previous)
        }
    }
}
