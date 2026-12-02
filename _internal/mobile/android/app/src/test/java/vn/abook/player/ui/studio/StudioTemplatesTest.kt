package vn.abook.player.ui.studio

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.RuntimeEnvironment
import vn.abook.player.StudioApi
import vn.abook.player.StudioError

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class StudioTemplatesTest {
    private val template = StudioBookTemplate("Example", "Voice A", NewProfile.Balanced, "", false, true)
    private fun preferences(vararg rows: StudioBookTemplate) = JSONObject().put("bookTemplates", JSONArray(rows.map { it.json() }))

    @Test fun operationsUseTheComputersLatestListAndCarryNoStoryInputs() = runBlocking {
        val calls = ArrayList<JSONObject>()
        var current = preferences(template)
        val source = object : StudioSource by FakeStudioSource(emptyList()) {
            override suspend fun bookTemplates(computer: String) = current
            override suspend fun bookTemplateOp(computer: String, body: JSONObject): JSONObject {
                assertEquals("computer-a", computer)
                calls.add(body)
                return current
            }
        }
        val state = StudioTemplatesState(StudioSession("computer-a", source, CoroutineScope(Dispatchers.Unconfined)))
        state.load(); assertEquals(listOf(template), state.rows)
        current = preferences(template, template.copy(name = "Concurrent edit"))
        state.save(template.copy(name = "New"))
        assertEquals(2, state.rows.size)
        assertEquals(setOf("op", "template"), calls.last().keys().asSequence().toSet())
        assertEquals(setOf("name", "narrator", "profile", "analysisModel", "startNow", "precastWait"), calls.last().getJSONObject("template").keys().asSequence().toSet())
        state.rename("Example", "Renamed")
        assertEquals("rename", calls.last().getString("op")); assertEquals("Example", calls.last().getString("from"))
        state.delete(template)
        assertEquals("delete", calls.last().getString("op")); assertTrue(state.canUndo)
        state.undo()
        assertEquals("restore", calls.last().getString("op")); assertEquals(0, calls.last().getInt("index")); assertFalse(state.canUndo)
    }

    @Test fun aFailedOrRepeatedWriteDoesNotInventASavedTemplate() = runBlocking {
        val gate = CompletableDeferred<JSONObject>()
        var calls = 0
        val source = object : StudioSource by FakeStudioSource(emptyList()) {
            override suspend fun bookTemplates(computer: String) = preferences(template)
            override suspend fun bookTemplateOp(computer: String, body: JSONObject): JSONObject { calls++; return gate.await() }
        }
        val state = StudioTemplatesState(StudioSession("a", source, CoroutineScope(Dispatchers.Unconfined)))
        state.load(); state.save(template); state.rename("Example", "Next")
        state.load()
        assertEquals(1, calls); assertTrue(state.busy)
        gate.completeExceptionally(StudioError.Offline())
        assertFalse(state.busy); assertEquals(listOf(template), state.rows); assertTrue(state.problem.isNotEmpty())
        assertFalse(state.canUndo)
    }

    @Test fun applyingAndResettingOnlyChangeReusableChoicesAndTheCreateBodyKeepsNarrator() {
        val state = StudioNewState(StudioSession("a", FakeStudioSource(emptyList()), CoroutineScope(Dispatchers.Unconfined)))
        state.editTitle("Original title"); state.editFirstPerson("Reader")
        state.applyTemplate(template)
        assertEquals("Original title", state.title); assertEquals("Reader", state.firstPerson)
        assertEquals(NewProfile.Balanced, state.profile); assertEquals("Voice A", state.narrator)
        assertFalse(state.startNow); assertTrue(state.wait)
        val body = StudioNewLogic.body(listOf("source"), state.title, state.profile, state.firstPerson, state.model, state.wait, state.startNow, state.narrator)
        assertEquals("Voice A", body.getString("narrator"))
        state.applyTemplate(null)
        assertEquals(NewProfile.High, state.profile); assertEquals("", state.narrator)
        assertTrue(state.startNow); assertFalse(state.wait); assertEquals("Original title", state.title)
        state.templates.page = 1; state.back()
        assertEquals(0, state.templates.page); assertEquals(NewStep.Source, state.step)
    }

    @Test fun templateCanSelectTheDefaultModelAfterAnotherModel() {
        val state = StudioNewState(StudioSession("a", FakeStudioSource(emptyList()), CoroutineScope(Dispatchers.Unconfined)))
        StudioNewState::class.java.getDeclaredField("models\$delegate").apply { isAccessible = true }
            .get(state).let { it as androidx.compose.runtime.MutableState<AnalysisModels?> }
            .value = AnalysisModels("model-a", listOf(AnalysisModel("model-a", 1, ""), AnalysisModel("model-b", 1, "")), true)
        state.pickModel("model-b")
        state.applyTemplate(template.copy(model = "model-a"))
        assertEquals("model-a", state.model)
        val body = StudioNewLogic.body(listOf("source"), "Title", state.profile, "", state.model, state.wait, state.startNow, state.narrator)
        assertEquals("model-a", body.getString("analysisModel"))
    }

    @Test fun aLateReadCannotOverwriteASuccessfulEdit() = runBlocking {
        val read = CompletableDeferred<JSONObject>()
        val source = object : StudioSource by FakeStudioSource(emptyList()) {
            override suspend fun bookTemplates(computer: String) = read.await()
            override suspend fun bookTemplateOp(computer: String, body: JSONObject) = preferences(template.copy(name = "New"))
        }
        val scope = CoroutineScope(Dispatchers.Unconfined)
        val state = StudioTemplatesState(StudioSession("a", source, scope))
        val loading = scope.launch { state.load() }
        state.save(template.copy(name = "New"))
        read.complete(preferences(template)); loading.join()
        assertEquals("New", state.rows.single().name)
    }

    @Test fun overwriteIsSentOnlyWhenExplicitlyRequestedAndPermissionFailuresPropagate() = runBlocking {
        var calls = 0
        val source = object : StudioSource by FakeStudioSource(emptyList()) {
            override suspend fun bookTemplateOp(computer: String, body: JSONObject): JSONObject {
                calls++; assertTrue(body.getBoolean("replace")); throw StudioError.ListenOnly()
            }
        }
        val session = StudioSession("a", source, CoroutineScope(Dispatchers.Unconfined))
        val state = StudioTemplatesState(session)
        state.save(template, replace = true)
        assertEquals(1, calls); assertTrue(session.listenOnly); assertFalse(state.busy)
    }

    @Test fun repositoryUsesExistingAllowedRoutesAndIndividualOperations() = runBlocking {
        val requests = ArrayList<Pair<String, String>>()
        val api = StudioApi(StudioApi.Transport { method, path, body ->
            requests.add(method to path)
            if (method == "POST") assertEquals("rename", body!!.getString("op"))
            preferences(template).toString()
        })
        val repo = StudioRepo(RuntimeEnvironment.getApplication(), { api })
        assertEquals("Example", StudioBookTemplate.list(repo.bookTemplates("a")).single().name)
        repo.bookTemplateOp("a", JSONObject().put("op", "rename").put("from", "Example").put("to", "Renamed"))
        assertEquals(listOf("GET" to "/api/preferences", "POST" to "/api/book-templates"), requests)
    }
}
