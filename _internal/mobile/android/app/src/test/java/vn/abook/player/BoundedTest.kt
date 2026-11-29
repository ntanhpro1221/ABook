package vn.abook.player

import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicLong
import java.util.concurrent.CountDownLatch
import java.util.concurrent.CyclicBarrier
import java.util.concurrent.TimeUnit
import java.util.concurrent.CopyOnWriteArrayList
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Việc song song có giới hạn (soát a101 F2): thứ tự, mức song song, trần thời gian. */
class BoundedTest {
    @Test
    fun results_keep_the_order_of_the_items_whatever_finishes_first() {
        val items = listOf(40L, 5L, 20L, 1L)
        val gates = List(items.size) { CountDownLatch(1) }
        val finished = CopyOnWriteArrayList<Long>()
        gates.last().countDown()
        val out = Bounded.map(items, 4, 10_000) { item, _ ->
            val index = items.indexOf(item)
            assertTrue(gates[index].await(TestTime.seconds(5), TimeUnit.SECONDS))
            finished += item
            if (index > 0) gates[index - 1].countDown()
            item
        }
        assertEquals(items.reversed(), finished)
        assertEquals(items, out)
    }

    @Test
    fun never_more_than_the_limit_at_once_and_workers_really_overlap() {
        val running = AtomicInteger()
        val peak = AtomicInteger()
        val together = CyclicBarrier(4)
        Bounded.map((1..8).toList(), 4, 10_000) { _, _ ->
            peak.accumulateAndGet(running.incrementAndGet(), ::maxOf)
            together.await(TestTime.seconds(5), TimeUnit.SECONDS)
            running.decrementAndGet()
        }
        assertEquals("all four workers must reach the barrier together", 4, peak.get())
    }

    @Test
    fun past_the_budget_the_remaining_items_are_told_not_to_use_the_network() {
        val asked = AtomicInteger()
        val now = AtomicLong()
        val out = Bounded.map((1..6).toList(), 1, 120, now::get) { _, expired ->
            if (!expired()) {
                asked.incrementAndGet()
                now.addAndGet(80_000_000)
            }
            expired()
        }
        assertEquals("every item still answers", 6, out.size)
        assertEquals("exactly two requests start before the virtual budget expires", 2, asked.get())
        assertFalse(out.first())
        assertTrue(out.last())
    }

    @Test
    fun an_error_in_one_item_surfaces_as_that_error() {
        val error = runCatching { Bounded.map(listOf(1, 2, 3), 3, 1000) { item, _ -> if (item == 2) throw IllegalStateException("hai") else item } }.exceptionOrNull()
        assertTrue(error is IllegalStateException)
        assertEquals("hai", error!!.message)
    }

    @Test
    fun an_empty_list_answers_at_once() {
        assertEquals(emptyList<Int>(), Bounded.map(emptyList<Int>(), 4, 1000) { item, _ -> item })
    }
}
