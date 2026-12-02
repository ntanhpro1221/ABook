package vn.abook.player.ui.studio

import androidx.compose.runtime.getValue
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import org.json.JSONObject
import vn.abook.player.StudioErrors

/** Only reusable choices cross this boundary; never story text, sources, title or skip consent. */
@Immutable
data class StudioBookTemplate(
    val name: String,
    val narrator: String,
    val profile: NewProfile,
    val model: String,
    val startNow: Boolean,
    val wait: Boolean,
) {
    fun json(): JSONObject = JSONObject().put("name", name).put("narrator", narrator).put("profile", profile.key)
        .put("analysisModel", model).put("startNow", startNow).put("precastWait", wait)

    companion object {
        fun list(preferences: JSONObject): List<StudioBookTemplate> {
            val rows = preferences.optJSONArray("bookTemplates") ?: return emptyList()
            return (0 until rows.length()).mapNotNull { index ->
                val row = rows.optJSONObject(index) ?: return@mapNotNull null
                val name = row.optString("name").trim()
                val profile = NewProfile.entries.firstOrNull { it.key == row.optString("profile") } ?: return@mapNotNull null
                if (name.isEmpty() || name.length > 40) null else StudioBookTemplate(
                    name, row.optString("narrator"), profile, row.optString("analysisModel"),
                    row.optBoolean("startNow", true), row.optBoolean("precastWait", false),
                )
            }.take(20)
        }
    }
}

/** Every edit is an operation against the computer's latest list, never a stale preferences PUT. */
@Stable
class StudioTemplatesState(private val session: StudioSession) {
    var page by mutableStateOf(0)
    var rows by mutableStateOf<List<StudioBookTemplate>>(emptyList())
        private set
    var busy by mutableStateOf(false)
        private set
    var problem by mutableStateOf("")
        private set
    private var removed by mutableStateOf<Pair<Int, StudioBookTemplate>?>(null)
    val canUndo: Boolean get() = removed != null
    private var generation = 0

    suspend fun load() {
        if (busy) return
        val mine = ++generation
        try {
            val loaded = StudioBookTemplate.list(session.source.bookTemplates(session.computer))
            if (generation != mine) return
            rows = loaded
            problem = ""
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Throwable) {
            if (generation == mine) fail(error)
        }
    }

    private fun fail(error: Throwable) {
        val failure = StudioErrors.of(error)
        session.note(failure)
        problem = StudioText.failure(failure)
    }

    private fun edit(body: JSONObject, done: () -> Unit = {}) {
        if (busy) return
        generation++
        busy = true; problem = ""
        session.scope.launch {
            try {
                rows = StudioBookTemplate.list(session.source.bookTemplateOp(session.computer, body))
                done()
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Throwable) {
                fail(error)
            } finally {
                busy = false
            }
        }
    }

    fun save(template: StudioBookTemplate, replace: Boolean = false, done: () -> Unit = {}) =
        edit(JSONObject().put("op", "save").put("template", template.json()).apply { if (replace) put("replace", true) }, done)

    fun rename(from: String, to: String, done: () -> Unit = {}) =
        edit(JSONObject().put("op", "rename").put("from", from).put("to", to.trim()), done)

    /** Called only after the sheet's explicit confirmation. */
    fun delete(template: StudioBookTemplate, done: () -> Unit = {}) {
        val index = rows.indexOfFirst { it.name == template.name }
        edit(JSONObject().put("op", "delete").put("name", template.name)) { removed = index to template; done() }
    }

    fun undo() {
        val previous = removed ?: return
        edit(JSONObject().put("op", "restore").put("index", previous.first).put("template", previous.second.json())) { removed = null }
    }
}
