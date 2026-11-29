package vn.abook.player

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import java.io.File
import java.util.concurrent.Executor

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class ScriptReadSchedulingTest {
    @get:Rule val scriptReads = ScriptReadRule()
    @get:Rule val diskWrites = DiskWriteRule()

    @Test fun aPendingReadCannotBeGivenToAnotherFixtureAndAnAtomicRewriteRemainsReadable() {
        val root = BookEditsFixtures.tempDir("script-scheduling")
        BookEditsFixtures.useStoreRoot(root)
        val manifest = File(root, "books/matrix/book.json")
        Store.writeAtomic(manifest, "{\"id\":\"matrix\",\"title\":\"First\"}")
        val queue = ArrayDeque<Runnable>()
        val previous = Streaming.useScriptExecutorForTests(Executor { queue.addLast(it) })
        try {
            Streaming.keepScript(RuntimeEnvironment.getApplication(), "matrix", 1)
            assertEquals(1, queue.size)
            assertThrows(IllegalStateException::class.java) { Streaming.useScriptExecutorForTests(null) }
            Store.writeAtomic(manifest, "{\"id\":\"matrix\",\"title\":\"Second\"}")
            queue.removeFirst().run()
            assertEquals("Second", Store.rawManifest("matrix")!!.getString("title"))
            assertTrue(manifest.parentFile!!.listFiles()!!.none { it.name.contains(".corrupt-") })
        } finally {
            while (queue.isNotEmpty()) queue.removeFirst().run()
            Streaming.useScriptExecutorForTests(previous)
            root.deleteRecursively()
        }
    }
}
