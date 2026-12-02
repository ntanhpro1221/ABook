package vn.abook.player.ui.devices

import vn.abook.player.UserText

import vn.abook.player.S

import android.content.Context
import androidx.compose.runtime.Immutable
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import vn.abook.player.RemotePlayers
import vn.abook.player.StudioAlerts

@Immutable
data class OtherPlayer(
    val device: String, val name: String, val book: String, val chapter: Int?, val title: String,
    val playing: Boolean, val known: Boolean, val position: Double, val duration: Double,
    val rate: Double, val age: Double, val buffering: Boolean, val cast: Boolean, val protocol: String,
    val sleep: String = "off", val kind: String = "phone",
    val volume: Int? = null,
) {
    fun positionAfter(seconds: Double): Double = (position + if (playing && !buffering) (age + seconds.coerceAtLeast(0.0)) * rate else 0.0)
        .coerceAtLeast(0.0).let { if (duration > 0) it.coerceAtMost(duration) else it }

    companion object {
        fun from(row: JSONObject): OtherPlayer {
            val state = row.optJSONObject("state") ?: JSONObject()
            return OtherPlayer(row.optString("device"), row.optString("name"), row.optString("localBookId"),
                if (state.isNull("chapterId")) null else state.optInt("chapterId"), state.optString("chapterTitle"),
                state.optBoolean("playing"), row.optBoolean("known"), state.optDouble("position", 0.0),
                state.optDouble("duration", 0.0), state.optDouble("rate", 1.0), row.optDouble("age", 0.0),
                state.optBoolean("buffering"), row.optString("via") == "cast", row.optString("protocol"),
                row.optJSONObject("sleep")?.optString("kind", "off") ?: "off", row.optString("kind", "phone"),
                row.optInt("volume", -1).takeIf { !row.isNull("volume") && it in 0..100 &&
                    row.optJSONObject("capabilities")?.optBoolean("volume", true) != false })
        }
    }
}

@Immutable data class StudioNoticeState(val enabled: Boolean = false, val permitted: Boolean = true)
@Immutable data class CompanionState(
    val players: List<OtherPlayer> = emptyList(), val notices: StudioNoticeState = StudioNoticeState(),
    val problem: String = "", val busy: Boolean = false, val receivedAt: Long = 0, val opening: String = "",
)

/** Same cores as the Devices screens; no polling while the Activity is hidden. */
interface CompanionCore {
    suspend fun scan() {}
    suspend fun players(): JSONArray
    suspend fun command(device: String, command: JSONObject)
    suspend fun notices(): StudioNoticeState
    suspend fun setNotices(enabled: Boolean): StudioNoticeState
}

class AndroidCompanionCore(private val context: Context) : CompanionCore {
    init { vn.abook.player.PhoneCast.init(context) }
    override suspend fun scan() = withContext(Dispatchers.IO) { vn.abook.player.PhoneCast.players.scan() }
    override suspend fun players() = withContext(Dispatchers.IO) { RemotePlayers.all(context) }
    override suspend fun command(device: String, command: JSONObject) = withContext(Dispatchers.IO) { RemotePlayers.command(context, device, command); Unit }
    override suspend fun notices() = withContext(Dispatchers.IO) { StudioNoticeState(StudioAlerts.enabled(context), StudioAlerts.permitted(context)) }
    override suspend fun setNotices(enabled: Boolean) = withContext(Dispatchers.IO) { StudioAlerts.setEnabled(context, enabled); notices() }
}

class CompanionRepo(private val core: CompanionCore, private val now: () -> Long = android.os.SystemClock::elapsedRealtime) {
    val hidden = MutableStateFlow<Set<String>>(emptySet())
    fun hide(player: OtherPlayer) { hidden.value = hidden.value + "${player.device}:${player.book}" }
    private val flow = MutableStateFlow(CompanionState())
    val state = flow.asStateFlow()
    private val seen = linkedSetOf<String>()
    private var generation = 0

    suspend fun refresh() {
        val started = generation
        try {
            val rows = core.players()
            if (started != generation || flow.value.busy) return
            // Lượt hỏi này qua được: lời "chưa nối được" của lượt trước hết đúng; lời của lệnh bị từ chối thì giữ.
            var problem = flow.value.problem.takeUnless { it == OFFLINE }.orEmpty()
            val players = (0 until rows.length()).map { index ->
                val row = rows.getJSONObject(index)
                val acks = row.optJSONArray("acks") ?: JSONArray()
                for (i in 0 until acks.length()) {
                    val ack = acks.getJSONObject(i)
                    val id = ack.optString("id")
                    if (id.isNotBlank() && seen.add(id) && !ack.optBoolean("ok"))
                        problem = S.s_0_1_fb62fe2a(row.optString("name"), ack.optString("message").ifBlank { S.s_khong_lam_duoc_lenh_nay_9dea7638 })
                }
                OtherPlayer.from(row)
            }
            while (seen.size > 256) seen.remove(seen.first())
            flow.value = flow.value.copy(players = players, notices = core.notices(), receivedAt = now(), problem = problem)
        } catch (cancelled: CancellationException) { throw cancelled }
        catch (_: Exception) { flow.value = flow.value.copy(problem = OFFLINE) }
    }

    private companion object {
        const val OFFLINE = S.s_chua_noi_duoc_may_kia_ad0a1976
    }

    suspend fun setNotices(enabled: Boolean) = attempt(S.s_chua_doi_duoc_a6c67cde) { flow.value = flow.value.copy(notices = core.setNotices(enabled)) }

    suspend fun findPlayers() = attempt { core.scan(); kotlinx.coroutines.delay(2_500) }.also { refresh() }

    suspend fun send(player: OtherPlayer, action: String, seconds: Double? = null, mode: String? = null, minutes: Int? = null, level: Int? = null): Boolean = attempt {
        if (action == "volume") require(player.cast && player.volume != null && level != null && level in 0..100)
        generation++
        val elapsed = (now() - flow.value.receivedAt) / 1000.0
        flow.value = flow.value.copy(receivedAt = now(), players = flow.value.players.map { old ->
            val at = old.positionAfter(elapsed)
            val fresh = old.copy(position = at, age = 0.0)
            if (old.device != player.device) fresh else when (action) {
                "toggle" -> fresh.copy(playing = !old.playing)
                "pause" -> fresh.copy(playing = false)
                "play" -> fresh.copy(playing = true)
                "skip" -> fresh.copy(position = (at + (seconds ?: 0.0)).coerceIn(0.0, old.duration.takeIf { it > 0 } ?: Double.MAX_VALUE))
                // Hẹn giờ ngủ hiện ngay dưới tay bạn, trước khi máy kia trả lời.
                "sleep" -> fresh.copy(sleep = if (mode == "chapter") "chapter" else if ((minutes ?: 0) > 0) "minutes" else "off")
                else -> fresh
            }
        })
        val command = JSONObject().put("action", action)
        if (action == "volume") command.put("level", level)
        seconds?.let { command.put("seconds", it) }; if (mode == "chapter") command.put("endOfChapter", true); minutes?.let { command.put("minutes", it) }
        core.command(player.device, command)
    }.also { refresh() }

    /** Pause acknowledgement must arrive before local playback starts, so two devices never play together. */
    suspend fun listenHere(player: OtherPlayer, start: (String, Int, Double) -> Unit): Boolean {
        val chapter = player.chapter ?: return false
        if (!player.known) return false
        val receivedAt = flow.value.receivedAt
        return attempt {
            generation++
            core.command(player.device, JSONObject().put("action", if (player.protocol == "gcast") "stop" else "pause"))
            start(player.book, chapter, player.positionAfter((now() - receivedAt) / 1000.0))
        }.also { refresh() }
    }

    suspend fun handOff(remote: OtherPlayer, local: vn.abook.player.ui.data.PlayerState, position: Double, pause: () -> Unit): Boolean {
        if (!local.hasTrack) return false
        if (remote.cast) flow.value = flow.value.copy(opening = S.s_dang_mo_tren_0_6d32dc4a(remote.name))
        return attempt {
            generation++
            core.command(remote.device, JSONObject().put("action", "load").put("bookId", local.bookId)
                .put("chapterId", local.chapterId).put("seconds", position))
            pause()
        }.also { flow.value = flow.value.copy(opening = ""); refresh() }
    }

    private suspend fun attempt(failure: String = S.s_chua_lam_duoc_8b442a06, block: suspend () -> Unit): Boolean {
        if (flow.value.busy) return false
        flow.value = flow.value.copy(busy = true, problem = "")
        return try { block(); true }
        catch (cancelled: CancellationException) { throw cancelled }
        catch (error: Exception) { flow.value = flow.value.copy(problem = DeviceText.failure(failure, UserText.of(error, ""))); false }
        finally { flow.value = flow.value.copy(busy = false) }
    }
}
