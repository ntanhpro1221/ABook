package vn.abook.player

import org.json.JSONArray
import org.json.JSONObject

/** Same DTO as webui.cast_capabilities; only implemented, evidenced commands. */
data class CastCapabilities(val volume: Boolean = false) {
    fun json(): JSONObject = JSONObject().put("rates", JSONArray().put(1.0))
        .put("volume", volume).put("sleep", true)
}
