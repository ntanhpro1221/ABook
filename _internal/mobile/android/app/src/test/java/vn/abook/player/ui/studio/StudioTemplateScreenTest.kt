package vn.abook.player.ui.studio

import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import vn.abook.player.ui.createAndroidComposeRule
import vn.abook.player.ui.theme.Abook
import vn.abook.player.ui.theme.AbookTheme
import vn.abook.player.ui.snapshot.captureRoboImage

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "w412dp-h850dp-xxhdpi")
class StudioTemplateScreenTest {
    @get:Rule val rule = createAndroidComposeRule<ComponentActivity>()

    @Test
    @Config(qualifiers = "w412dp-h360dp-xxhdpi")
    fun templateSaveStaysVisibleWithTheNameFieldInAShortWindow() {
        val state = StudioNewState(StudioSession("a", FakeStudioSource(), CoroutineScope(Dispatchers.Unconfined)))
        rule.setContent {
            AbookTheme(false) {
                Column(Modifier.fillMaxSize().background(Abook.colors.bg).verticalScroll(rememberScrollState())) { StudioTemplateSection(state) }
            }
        }
        rule.onNodeWithTag("studio_templates").performClick()
        rule.onNodeWithTag("studio_template_new").performScrollTo().performClick()
        rule.onNodeWithTag("studio_template_name").performClick().performTextInput("Example")
        rule.waitForIdle()
        rule.onNodeWithText("Lưu").assertIsDisplayed()
        val save = rule.onNodeWithText("Lưu").getUnclippedBoundsInRoot()
        val root = rule.onRoot().getUnclippedBoundsInRoot()
        assertTrue("save remains entirely above the short viewport bottom", save.bottom <= root.bottom)
    }

    private fun capture(dark: Boolean) {
        val template = StudioBookTemplate("Example", "Voice A", NewProfile.Balanced, "", false, true)
        val source = object : StudioSource by FakeStudioSource() {
            override suspend fun bookTemplates(computer: String) = JSONObject().put("bookTemplates", JSONArray().put(template.json()))
        }
        val state = StudioNewState(StudioSession("a", source, CoroutineScope(Dispatchers.Unconfined)))
        rule.setContent {
            AbookTheme(dark) {
                Column(Modifier.fillMaxSize().background(Abook.colors.bg).verticalScroll(rememberScrollState())) { StudioTemplateSection(state) }
            }
        }
        rule.onNodeWithTag("studio_templates").performClick()
        rule.onNodeWithTag("studio_template_apply_0").assertIsDisplayed()
        rule.onRoot().captureRoboImage("src/test/snapshots/p3_studio_templates_${if (dark) "dark" else "light"}.png")
    }

    @Test fun captureLightTemplateChoices() = capture(false)
    @Test fun captureDarkTemplateChoices() = capture(true)

    @Test fun templateApplyRenameBackAndDeleteConfirmationStayWithinTheWizard() {
        val template = StudioBookTemplate("Example", "Voice A", NewProfile.Balanced, "", false, true)
        val operations = ArrayList<JSONObject>()
        val preferences = JSONObject().put("bookTemplates", JSONArray().put(template.json()))
        val source = object : StudioSource by FakeStudioSource() {
            override suspend fun bookTemplates(computer: String) = preferences
            override suspend fun bookTemplateOp(computer: String, body: JSONObject): JSONObject {
                operations.add(body)
                return if (body.getString("op") == "delete") JSONObject().put("bookTemplates", JSONArray()) else preferences
            }
        }
        val state = StudioNewState(StudioSession("a", source, CoroutineScope(Dispatchers.Unconfined)))
        rule.setContent {
            AbookTheme(false) {
                Column(Modifier.fillMaxSize().background(Abook.colors.bg).verticalScroll(rememberScrollState())) { StudioTemplateSection(state) }
            }
        }
        rule.onNodeWithTag("studio_templates").performClick()
        rule.onNodeWithTag("studio_template_apply_0").performScrollTo().performClick()
        rule.runOnIdle { assertEquals("Voice A", state.narrator); assertEquals(NewProfile.Balanced, state.profile); assertTrue(operations.isEmpty()) }
        rule.onNodeWithTag("studio_template_rename_0").performScrollTo().performClick()
        rule.onNodeWithTag("studio_template_name").assertIsDisplayed()
        rule.runOnIdle { state.back() }
        rule.onNodeWithTag("studio_template_apply_0").assertIsDisplayed()
        rule.onNodeWithTag("studio_template_delete_0").performScrollTo().performClick()
        rule.onNodeWithTag("destructive_confirm").assertIsDisplayed()
        rule.runOnIdle { assertTrue(operations.isEmpty()) }
        rule.onNodeWithTag("destructive_accept").performClick()
        rule.runOnIdle { assertEquals("delete", operations.single().getString("op")) }
        rule.onNodeWithTag("studio_template_undo").performScrollTo().performClick()
        rule.runOnIdle { assertEquals("restore", operations.last().getString("op")) }
        rule.onNodeWithTag("studio_template_new").performScrollTo().performClick()
        rule.onNodeWithTag("studio_template_name").performTextInput("Example")
    }
}
