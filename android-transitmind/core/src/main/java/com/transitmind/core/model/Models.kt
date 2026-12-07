package com.transitmind.core.model

import com.google.gson.annotations.SerializedName

data class Stop(
    @SerializedName("stopId") val id: String,
    val name: String,
    val lat: Double,
    val lon: Double,
    val distanceM: Double? = null,
)

data class Bus(
    @SerializedName("busId") val id: String,
    val currentStop: String,
    @SerializedName("currentOccupancy") val occupancy: Int,
    val capacity: Int,
    val crowdPct: Double,
    val crowdLevel: String,
    val crowdLabel: String,
    val confidence: Double,
    val crowdSource: String,
    val freshness: String,
    val dataAge: Double?,
    val etaMin: Double = 0.0,
    val estimatedArrivalAt: String? = null,
    val latitude: Double? = null,
    val longitude: Double? = null,
    val speedKph: Double? = null,
    val direction: Int = 1,
)

data class Prediction(val forStop: String, val stopsAhead: Int, val crowdPct: Double, val crowdLevel: String, val confidence: Double, val crowdSource: String, val freshness: String, val dataAge: Double?)
data class TypicalCrowdPoint(val hour: Int, val crowdPct: Double?)
data class JourneyOption(
    val bus: Bus,
    val boardingPrediction: Prediction?,
    val routePredictions: List<Prediction>,
    val recommendation: String? = null,
    val destinationEtaMin: Double? = null,
    val estimatedDestinationArrivalAt: String? = null,
)
data class JourneyResult(val origin: String, val destination: String, val options: List<JourneyOption>, val recommendation: String?)
data class AlertEvent(val id: String, val title: String, val body: String, val busId: String?, val routeId: String?, val stopId: String?, val crowdLevel: String?, val createdAt: String)

/** "Park Street (S03)" when the name is known, otherwise just the code. */
fun stopLabel(id: String, names: Map<String, String>): String = names[id]?.let { "$it ($id)" } ?: id

fun formatArrivalClock(isoString: String?, fallbackEtaMin: Double? = null): String {
    val instant = isoString?.let { runCatching { java.time.Instant.parse(it) }.getOrNull() }
        ?: fallbackEtaMin?.let { java.time.Instant.now().plusSeconds((it * 60.0).toLong().coerceAtLeast(0L)) }
        ?: return "--:--"
    val local = instant.atZone(java.time.ZoneId.systemDefault()).toLocalTime()
    return local.format(java.time.format.DateTimeFormatter.ofPattern("h:mm a"))
}
