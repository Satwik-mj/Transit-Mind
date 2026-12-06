package com.transitmind.core.repository

import com.google.gson.Gson
import com.transitmind.core.db.CacheDao
import com.transitmind.core.db.CachedBus
import com.transitmind.core.db.CachedStop
import com.transitmind.core.model.*

class CachedTransitRepository(private val network: TransitRepository, private val cache: CacheDao): TransitRepository {
    private val gson = Gson()
    override suspend fun nearby(lat: Double, lon: Double): List<Stop> = runCatching { network.nearby(lat, lon).also { it.forEach { s -> cache.saveStop(CachedStop(s.id, gson.toJson(s), System.currentTimeMillis())) } } }.getOrElse { cache.stops().mapNotNull { runCatching { gson.fromJson(it.json, Stop::class.java) }.getOrNull() } }
    override suspend fun buses(routeId: String): List<Bus> = runCatching { network.buses(routeId).also { it.forEach { b -> cache.saveBus(CachedBus(b.id, gson.toJson(b), System.currentTimeMillis())) } } }.getOrElse { cache.buses().mapNotNull { runCatching { gson.fromJson(it.json, Bus::class.java) }.getOrNull() } }
    override suspend fun busesAtStop(stopId: String): List<Bus> = runCatching { network.busesAtStop(stopId) }.getOrElse { emptyList() }
    override suspend fun routeStops(routeId: String): List<Stop> = runCatching { network.routeStops(routeId) }.getOrElse { emptyList() }
    override suspend fun bus(busId: String): Bus = runCatching { network.bus(busId).also { cache.saveBus(CachedBus(it.id, gson.toJson(it), System.currentTimeMillis())) } }.getOrElse { cache.buses().first { it.id == busId }.let { gson.fromJson(it.json, Bus::class.java) } }
    override suspend fun forecast(busId: String, stopId: String) = runCatching { network.forecast(busId, stopId) }.getOrElse { emptyList() }
    override suspend fun typical(stopId: String) = runCatching { network.typical(stopId) }.getOrElse { emptyList() }
    override suspend fun journey(origin: String, destination: String, preference: String) = runCatching { network.journey(origin, destination, preference) }.getOrElse { JourneyResult(origin, destination, buses("R1").map { JourneyOption(it, null, emptyList()) }, "Offline: showing cached buses") }
    override suspend fun subscribe(stopId: String?, routeId: String?, threshold: String, enabled: Boolean) = runCatching { network.subscribe(stopId, routeId, threshold, enabled) }.getOrDefault(false)
    override suspend fun alertEvents() = runCatching { network.alertEvents() }.getOrElse { emptyList() }
    override suspend fun registerDevice(deviceId: String, fcmToken: String) = runCatching { network.registerDevice(deviceId, fcmToken) }.getOrDefault(false)
}
