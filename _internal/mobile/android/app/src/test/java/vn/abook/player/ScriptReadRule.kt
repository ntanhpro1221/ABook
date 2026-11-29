package vn.abook.player

import org.junit.rules.ExternalResource
import java.util.concurrent.Executor

/** Local manifest logic owns its reads. PlaybackIoOffMainTest keeps the real background executor. */
class ScriptReadRule : ExternalResource() {
    private var previous: Executor? = null
    override fun before() { previous = Streaming.useScriptExecutorForTests(Executor { it.run() }) }
    override fun after() { Streaming.useScriptExecutorForTests(previous) }
}
