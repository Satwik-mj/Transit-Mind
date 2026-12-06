package com.transitmind.core.alerts

import android.content.Context

class AlertPreferences(context: Context) {
    private val prefs = context.getSharedPreferences("transitmind_alerts", Context.MODE_PRIVATE)
    var lessCrowded: Boolean
        get() = prefs.getBoolean("lessCrowded", true)
        set(v) = prefs.edit().putBoolean("lessCrowded", v).apply()
    var approaching: Boolean
        get() = prefs.getBoolean("approaching", true)
        set(v) = prefs.edit().putBoolean("approaching", v).apply()
    var threshold: String
        get() = prefs.getString("threshold", "MEDIUM") ?: "MEDIUM"
        set(v) = prefs.edit().putString("threshold", v).apply()
}
