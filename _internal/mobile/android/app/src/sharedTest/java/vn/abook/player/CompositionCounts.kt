package vn.abook.player

import androidx.compose.runtime.CompositionTracer
import androidx.compose.runtime.InternalComposeTracingApi
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicInteger

/** Counts real compiler trace entries without adding probes to production composables. */
@OptIn(InternalComposeTracingApi::class)
class CompositionCounts(private val traceSections: Boolean = false) : CompositionTracer {
    private val entries = ConcurrentHashMap<String, AtomicInteger>()
    override fun isTraceInProgress() = true
    override fun traceEventStart(key: Int, dirty1: Int, dirty2: Int, info: String) {
        entries.getOrPut(info) { AtomicInteger() }.incrementAndGet()
        if (traceSections) android.os.Trace.beginSection(info.substringBefore(" (").take(127))
    }
    override fun traceEventEnd() { if (traceSections) android.os.Trace.endSection() }
    fun snapshot(): Map<String, Int> = entries.mapValues { it.value.get() }
    fun clear() = entries.clear()
}
