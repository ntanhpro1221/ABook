package vn.abook.player

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.test.core.app.ApplicationProvider
import java.io.File
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import vn.abook.player.ui.data.LibraryRepo
import vn.abook.player.ui.data.SaveStep

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class SaveNewCopyTest {
    private lateinit var context: Context

    @Before fun isolate() {
        context = ApplicationProvider.getApplicationContext()
        BookEditsFixtures.useStoreRoot(BookEditsFixtures.tempDir("save-new-copy"))
    }

    @Test fun repeatedSaveAlwaysAsksForANewDocumentEvenWithAnOldGrant() = runBlocking {
        val old = File(context.cacheDir, "previous-export.abook").apply { writeText("previous bytes") }
        context.getSharedPreferences("book_saves", Context.MODE_PRIVATE).edit()
            .putString("local", "abook|${Uri.fromFile(old)}").commit()
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
        try {
            val repo = LibraryRepo(context, scope)
            repeat(2) {
                val step = repo.saveKept("local")
                assertTrue(step is SaveStep.Ask)
                val ask = step as SaveStep.Ask
                assertEquals(Intent.ACTION_CREATE_DOCUMENT, ask.intent.action)
                assertFalse(ask.project)
                assertEquals(0, ask.intent.flags and Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
                assertEquals("previous bytes", old.readText())
            }
        } finally { scope.cancel() }
    }

    @Test fun aProviderReturningANonemptyDocumentCannotTruncateIt() {
        val old = File(context.cacheDir, "nonempty-export.abook").apply { writeText("keep this export") }
        try {
            BookSaves.write(context, "local", Uri.fromFile(old), false)
            fail("Existing document must be refused before packaging or truncation")
        } catch (_: java.io.IOException) {
            assertEquals("keep this export", old.readText())
        }
    }

    @Test fun projectSaveKeepsItsTypeAndUsesCreateDocument() {
        val intent = BookSaves.askIntent("local", true)
        assertEquals(Intent.ACTION_CREATE_DOCUMENT, intent.action)
        assertEquals(BookFileImport.PROJECT_MIMETYPE, intent.type)
        assertTrue(intent.getStringExtra(Intent.EXTRA_TITLE)!!.endsWith(".abookproj"))
    }
}
