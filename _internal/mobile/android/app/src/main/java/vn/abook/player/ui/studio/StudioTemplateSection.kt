package vn.abook.player.ui.studio

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.imePadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import vn.abook.player.S
import vn.abook.player.ui.addbook.BookField
import vn.abook.player.ui.addbook.FieldGroup
import vn.abook.player.ui.components.DestructiveConfirm
import vn.abook.player.ui.components.Fold
import vn.abook.player.ui.components.InlineProblem
import vn.abook.player.ui.components.PrimaryButton
import vn.abook.player.ui.components.RowHint
import vn.abook.player.ui.components.SheetPages
import vn.abook.player.ui.components.TextAction
import vn.abook.player.ui.components.RowLine
import vn.abook.player.ui.components.Reveal
import vn.abook.player.ui.data.dotJoin
import vn.abook.player.ui.theme.Dim

/** A second sheet page owns save/rename. Back returns to the template list first. */
@Composable
internal fun StudioTemplateSection(state: StudioNewState) {
    val templates = state.templates
    var name by remember { mutableStateOf("") }
    var original by remember { mutableStateOf<StudioBookTemplate?>(null) }
    var deleting by remember { mutableStateOf<StudioBookTemplate?>(null) }
    var replacing by remember { mutableStateOf<StudioBookTemplate?>(null) }
    LaunchedEffect(templates) { templates.load() }
    BackHandler(templates.page > 0) { state.back() }
    Fold(S.s_mau_thiet_lap_be32f35e, "studio_templates", summary = dotJoin(S.s_giong_ke_b209f686, state.narrator.ifEmpty { S.s_mac_dinh_9a1af367 })) {
        RowHint(S.s_mau_luu_giong_chat_luong_va_cach_tao_sach_143fa4bf)
        InlineProblem(templates.problem, null, "studio_templates_problem")
        SheetPages(templates.page, { it }, "studio_templates_pages") { shown ->
            Column(Modifier.fillMaxWidth()) {
                if (shown == 0) {
                    TextAction(S.s_mac_dinh_9a1af367, { state.applyTemplate(null) }, "studio_template_default", Modifier.fillMaxWidth(), align = Alignment.CenterStart, enabled = !templates.busy)
                    RowLine()
                    for ((index, template) in templates.rows.withIndex()) {
                        // Name + summary on the left, rename/delete compact on the same row (not spread across the width).
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                TextAction(template.name, { state.applyTemplate(template) }, "studio_template_apply_$index", Modifier.fillMaxWidth(), align = Alignment.CenterStart, enabled = !templates.busy)
                                RowHint(dotJoin(template.narrator.ifEmpty { S.s_mac_dinh_9a1af367 }, template.profile.label))
                            }
                            TextAction(S.s_doi_ten_a2a0dc70, { original = template; name = template.name; templates.page = 1 }, "studio_template_rename_$index", Modifier.padding(horizontal = Dim.s8), enabled = !templates.busy)
                            TextAction(S.s_xoa_777195ab, { deleting = template }, "studio_template_delete_$index", Modifier.padding(start = Dim.s8, end = Dim.s4), danger = true, enabled = !templates.busy)
                        }
                        RowLine()
                    }
                    TextAction(S.s_luu_thanh_mau_3b28bc8b, { original = null; name = ""; templates.page = 1 }, "studio_template_new", Modifier.fillMaxWidth(), align = Alignment.CenterStart, enabled = !templates.busy)
                    Reveal(templates.canUndo) { TextAction(S.s_hoan_tac_e72ff675, templates::undo, "studio_template_undo", Modifier.fillMaxWidth(), enabled = !templates.busy) }
                } else {
                    FieldGroup(Modifier.fillMaxWidth().imePadding()) {
                    BookField(S.s_ten_mau_f037fdd2, name, { name = it.take(40) }, "studio_template_name", enabled = !templates.busy)
                    PrimaryButton(S.s_luu_e91f26c0, {
                        val before = original
                        if (before == null) {
                            val next = state.currentTemplate(name.trim())
                            if (templates.rows.any { it.name.equals(next.name, ignoreCase = true) }) replacing = next
                            else templates.save(next) { templates.page = 0 }
                        } else templates.rename(before.name, name) { templates.page = 0 }
                    }, Modifier.fillMaxWidth(), enabled = name.isNotBlank() && !templates.busy, pending = templates.busy)
                    TextAction(S.s_quay_lai_6d793582, state::back, "studio_template_back", Modifier.fillMaxWidth(), enabled = !templates.busy)
                    }
                }
            }
        }
    }
    DestructiveConfirm(
        visible = deleting != null, title = S.s_xoa_0_179508ae(deleting?.name.orEmpty()),
        description = S.s_mau_luu_giong_chat_luong_va_cach_tao_sach_143fa4bf,
        onCancel = { if (!templates.busy) deleting = null },
        onConfirm = { deleting?.let { templates.delete(it) { deleting = null } } },
        pending = templates.busy, problem = templates.problem,
    )
    DestructiveConfirm(
        visible = replacing != null, title = S.s_ghi_de_5e4cd1eb,
        description = S.s_da_co_mau_8527783b + replacing?.name.orEmpty() + S.s_ghi_de_bang_cac_lua_chon_hien_tai_c2f33cd5,
        onCancel = { if (!templates.busy) replacing = null },
        onConfirm = { replacing?.let { templates.save(it, replace = true) { replacing = null; templates.page = 0 } } },
        label = S.s_ghi_de_5e4cd1eb, pending = templates.busy, problem = templates.problem,
    )
}
