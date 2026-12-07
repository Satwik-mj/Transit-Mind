package com.transitmind.core.repository

import com.transitmind.core.model.*
import com.transitmind.core.network.*

interface TransitRepository {
    suspend fun nearby(lat: Double, lon: Double): List<Stop>
    suspend fun buses(routeId: String): List<Bus>
    suspend fun busesAtStop(stopId: String): List<Bus>
    suspend fun routeStops(routeId: String): List<Stop>
    suspend fun bus(busId: String): Bus
    suspend fun forecast(busId: String, stopId: String): List<Prediction>
    suspend fun typical(stopId: String): List<TypicalCrowdPoint>
    suspend fun journey(origin: String, destination: String, preference: String): JourneyResult
    suspend fun subscribe(stopId: String?, routeId: String?, threshold: String, enabled: Boolean): Boolean
    suspend fun alertEvents(): List<AlertEvent>
    suspend fun registerDevice(deviceId: String, fcmToken: String): Boolean
}

class ApiTransitRepository(private val api: TransitMindApi): TransitRepository {
    override suspend fun nearby(lat: Double, lon: Double) = api.nearby(lat,lon).stops
    override suspend fun buses(routeId: String) = api.routeBuses(routeId).buses
    override suspend fun busesAtStop(stopId: String): List<Bus> {
        val routes = listOf("R1", "R2", "R3")
        return routes.flatMap { routeId ->
            val path = runCatching { api.routeStops(routeId).stops }.getOrDefault(emptyList())
            val targetIndex = path.indexOfFirst { it.id == stopId }
            if (targetIndex >= 0) runCatching { api.routeBuses(routeId, stopId).buses }.getOrDefault(emptyList()).filter { bus ->
                val currentIndex = path.indexOfFirst { it.id == bus.currentStop }
                currentIndex >= 0 && currentIndex <= targetIndex
            } else emptyList()
        }.distinctBy { it.id }.sortedBy { it.etaMin }
    }
    override suspend fun routeStops(routeId: String) = api.routeStops(routeId).stops
    override suspend fun bus(busId: String) = api.bus(busId)
    override suspend fun forecast(busId: String, stopId: String) = api.forecast(busId,stopId).predictions
    override suspend fun typical(stopId: String) = api.typical(stopId).points
    override suspend fun journey(origin: String,destination: String,preference: String) = api.journey(JourneyRequest(origin,destination,preference)).let { JourneyResult(it.originStopId,it.destinationStopId,it.options,it.recommendation?.get("reason")?.toString()) }
    override suspend fun subscribe(stopId: String?, routeId: String?, threshold: String, enabled: Boolean) = api.subscribe(AlertSubscriptionRequest(stopId,routeId,threshold,enabled)).accepted
    override suspend fun alertEvents() = api.alertEvents().events
    override suspend fun registerDevice(deviceId: String, fcmToken: String) = runCatching { api.registerDevice(DeviceRegistrationRequest(deviceId, fcmToken)); true }.getOrDefault(false)
}

class FakeTransitRepository: TransitRepository {
    // Static sample data is used only by the fakeDebug build variant. Live capacity
    // and occupancy are supplied by the simulator through the API in prodDebug.
    private val stops = listOf(
        Stop("S01", "Maidan", 22.5577, 88.3450), Stop("S02", "Esplanade", 22.5646, 88.3514),
        Stop("S03", "Park Street", 22.5528, 88.3526), Stop("S04", "Rabindra Sadan", 22.5448, 88.3469),
        Stop("S05", "Netaji Bhavan", 22.5377, 88.3427), Stop("S06", "Jatin Das Park", 22.5245, 88.3432),
        Stop("S07", "Kalighat", 22.5187, 88.3426), Stop("S08", "Tollygunge", 22.4982, 88.3500),
        Stop("S09", "Hazra", 22.5258, 88.3470), Stop("S10", "Gariahat", 22.5180, 88.3660),
        Stop("S11", "Ballygunge", 22.5280, 88.3640), Stop("S12", "Rashbehari", 22.5160, 88.3510),
        Stop("S13", "Sealdah", 22.5670, 88.3690), Stop("S14", "College Street", 22.5730, 88.3630),
        Stop("S15", "Shyambazar", 22.6010, 88.3730), Stop("S16", "Ultadanga", 22.5930, 88.3920),
        Stop("S17", "Salt Lake Stadium", 22.5690, 88.4000), Stop("S18", "Karunamoyee", 22.5800, 88.4170),
        Stop("S19", "City Centre", 22.5890, 88.4080), Stop("S20", "Sector V", 22.5690, 88.4330)
    )
    private val routes = mapOf(
        "R1" to listOf("S01","S02","S03","S04","S05","S06","S07","S08"),
        "R2" to listOf("S09","S10","S11","S12","S13","S14","S15"),
        "R3" to listOf("S15","S16","S17","S18","S19","S20"),
    )
    // Mirrors domain/demo_fleet.py: 5 buses starting up + 5 starting down on every route, spread along the route.
    private data class FakeBus(val id: String, val route: String, val capacity: Int, val direction: Int, val startIndex: Int)
    private val fleet: List<FakeBus> = buildList {
        val originalIds = mapOf("R1" to listOf("BUS-01", "BUS-02"), "R2" to listOf("BUS-03", "BUS-04"), "R3" to listOf("BUS-05", "BUS-06"))
        val capacities = mapOf("R1" to 40, "R2" to 45, "R3" to 50)
        var next = 7
        for ((route, path) in routes) for (direction in listOf(1, -1)) for (slot in 0 until 5) {
            val id = if (slot == 0) originalIds.getValue(route)[if (direction == 1) 0 else 1] else "BUS-%02d".format(next++)
            add(FakeBus(id, route, capacities.getValue(route), direction, (slot * (path.size - 1) / 5.0 + 0.5).toInt()))
        }
    }
    private val buses = fleet.map { f ->
        val basePath = routes.getValue(f.route)
        val path = if (f.direction == -1) basePath.reversed() else basePath
        Bus(f.id, path[f.startIndex], 0, f.capacity, 0.0, "LOW", "Sample only", .5, "DEMO", "UNAVAILABLE", null, 8.0, direction = f.direction)
    }
    private val busRoutes = fleet.associate { it.id to it.route }

    override suspend fun nearby(lat: Double, lon: Double) = stops.sortedBy { distanceMeters(lat, lon, it.lat, it.lon) }.map { it.copy(distanceM=distanceMeters(lat,lon,it.lat,it.lon)) }
    override suspend fun buses(routeId: String) = buses.filter { busRoutes[it.id] == routeId }
    override suspend fun busesAtStop(stopId: String): List<Bus> = buses.filter { bus ->
        val basePath = routes[busRoutes[bus.id]] ?: emptyList()
        val path = if (bus.direction == -1) basePath.reversed() else basePath
        val target = path.indexOf(stopId)
        val current = path.indexOf(bus.currentStop)
        target >= 0 && current >= 0 && current <= target
    }
    override suspend fun routeStops(routeId: String) = routes[routeId].orEmpty().mapNotNull { id -> stops.firstOrNull { it.id == id } }
    override suspend fun bus(busId: String) = buses.first { it.id==busId }
    override suspend fun forecast(busId: String, stopId: String) = (0..4).map { n -> val b=buses.first{it.id==busId}; val p=(b.crowdPct + n*5).coerceAtMost(100.0); Prediction(stopId,n,p,level(p),(.9-n*.07).coerceAtLeast(.55),"DEMO","FRESH",b.dataAge) }
    override suspend fun typical(stopId: String) = (0..23).map { hour -> TypicalCrowdPoint(hour, (32 + 38*Math.exp(-((hour-8)*(hour-8))/20.0) + 18*Math.exp(-((hour-18)*(hour-18))/18.0)).coerceAtMost(100.0)) }
    override suspend fun journey(origin: String,destination: String,preference: String): JourneyResult {
        val originStop = stops.firstOrNull { it.id.equals(origin.trim(), true) || it.name.equals(origin.trim(), true) }
        val destinationStop = stops.firstOrNull { it.id.equals(destination.trim(), true) || it.name.equals(destination.trim(), true) }
        if (originStop == null || destinationStop == null || originStop.id == destinationStop.id) return JourneyResult(origin,destination,emptyList(),"Select two different valid stops from the stop list.")
        val matches = buses.mapNotNull { bus ->
            val basePath = routes[busRoutes[bus.id]] ?: return@mapNotNull null
            val path = if (bus.direction == -1) basePath.reversed() else basePath
            val from = path.indexOf(originStop.id); val to = path.indexOf(destinationStop.id); val current = path.indexOf(bus.currentStop)
            if (from < 0 || to <= from || current < 0 || current > from) return@mapNotNull null
            val predicted = bus.crowdPct
            JourneyOption(bus, Prediction(originStop.id,from-current,predicted,bus.crowdLevel,bus.confidence,bus.crowdSource,bus.freshness,bus.dataAge), emptyList(), "${path.subList(from,to+1).joinToString(" → ") { id -> stops.first { it.id==id }.name }}")
        }
        val sorted = when(preference) { "MAX_COMFORT" -> matches.sortedBy { it.bus.crowdPct }; "FASTEST" -> matches.sortedBy { it.bus.etaMin }; else -> matches.sortedBy { it.bus.etaMin + it.bus.crowdPct*.05 } }
        return JourneyResult(originStop.id,destinationStop.id,sorted,if(sorted.isEmpty()) "No direct demo bus serves ${originStop.name} → ${destinationStop.name} in the correct direction." else "${sorted.size} matching direct bus service(s). Only buses serving both stops in order are shown.")
    }
    override suspend fun subscribe(stopId: String?, routeId: String?, threshold: String, enabled: Boolean)=true
    override suspend fun alertEvents()=listOf(AlertEvent("demo-1","Less crowded bus is arriving","BUS-01 is seats likely (45% full).","BUS-01","R1","S03","LOW","2026-11-16T15:00:00Z"))
    override suspend fun registerDevice(deviceId:String,fcmToken:String)=true
    private fun level(p:Double)=when{p<60->"LOW";p<=85->"MEDIUM";p<100->"HIGH";else->"FULL"}
    private fun distanceMeters(aLat:Double,aLon:Double,bLat:Double,bLon:Double):Double { val x=Math.toRadians(bLon-aLon)*6371000*Math.cos(Math.toRadians(aLat)); val y=Math.toRadians(bLat-aLat)*6371000; return Math.hypot(x,y) }
}
