package com.transitmind.core.network

import com.transitmind.core.model.*
import retrofit2.http.*

data class NearbyResponse(val stops: List<Stop>)
data class BusesResponse(val routeId: String, val buses: List<Bus>)
data class RouteStopsResponse(val routeId: String, val routeName: String, val stops: List<Stop>)
data class ForecastResponse(val busId: String, val stopId: String, val predictions: List<Prediction>)
data class TypicalResponse(val stopId: String, val points: List<TypicalCrowdPoint>)
data class JourneyRequest(val originStopId: String, val destinationStopId: String, val preference: String = "BALANCED")
data class JourneyResponse(val originStopId: String, val destinationStopId: String, val options: List<JourneyOption>, val recommendation: Map<String, Any>?)
data class DeviceRegistrationRequest(val deviceId: String, val fcmToken: String)
data class AlertSubscriptionRequest(val stopId: String? = null, val routeId: String? = null, val crowdThreshold: String = "MEDIUM", val enabled: Boolean = true)
data class AlertSubscriptionResponse(val accepted: Boolean, val subscription: Map<String, Any>?)
data class AlertEventsResponse(val events: List<AlertEvent>)
data class ETMStop(val stopId: String, val name: String, val sequence: Int)
data class ETMBusContext(val vehicleId: String, val routeId: String, val routeName: String, val direction: Int, val currentStopId: String, val currentStopName: String, val stopSeq: Int, val tripId: String, val occupancy: Int, val capacity: Int, val stopMode: String = "AUTO", val stops: List<ETMStop>)
data class ETMContextResponse(val buses: List<ETMBusContext>)
data class ETMStopModeRequest(val vehicle_id: String, val mode: String)
data class ETMAdvanceStopRequest(val vehicle_id: String, val device_id: String = "ANDROID-ETM")
data class ETMTicketPurchaseRequest(val vehicle_id: String, val to_stop_id: String, val fare_type: String, val passengers: Int, val device_id: String)
data class ETMTicketReceipt(val accepted: Boolean, val ticketId: String, val eventId: String, val vehicleId: String, val routeId: String, val fromStopId: String, val fromStopName: String, val toStopId: String, val toStopName: String, val passengers: Int, val fareType: String, val farePerPassenger: Double, val totalFare: Double, val occupancy: Int, val capacity: Int, val issuedAt: String)

interface TransitMindApi {
    @GET("v1/stops/nearby") suspend fun nearby(@Query("lat") lat: Double, @Query("lon") lon: Double, @Query("radius_m") radiusM: Int = 20000): NearbyResponse
    @GET("v1/routes/{routeId}/stops") suspend fun routeStops(@Path("routeId") routeId: String): RouteStopsResponse
    @GET("v1/routes/{routeId}/buses") suspend fun routeBuses(@Path("routeId") routeId: String): BusesResponse
    @GET("v1/buses/{busId}") suspend fun bus(@Path("busId") busId: String): Bus
    @GET("v1/buses/{busId}/eta") suspend fun eta(@Path("busId") busId: String, @Query("stop_id") stopId: String): EtaResponse
    @GET("v1/buses/{busId}/forecast") suspend fun forecast(@Path("busId") busId: String, @Query("stop_id") stopId: String): ForecastResponse
    @GET("v1/stops/{stopId}/typical-crowd") suspend fun typical(@Path("stopId") stopId: String): TypicalResponse
    @POST("v1/journeys/search") suspend fun journey(@Body request: JourneyRequest): JourneyResponse
    @POST("v1/alerts/devices") suspend fun registerDevice(@Body request: DeviceRegistrationRequest): Map<String, Any>
    @POST("v1/alerts/subscriptions") suspend fun subscribe(@Body request: AlertSubscriptionRequest): AlertSubscriptionResponse
    @GET("v1/alerts/events") suspend fun alertEvents(@Query("limit") limit: Int = 50): AlertEventsResponse
    @GET("v1/etm/context") suspend fun etmContext(): ETMContextResponse
    @POST("v1/etm/stop-mode") suspend fun setStopMode(@Body request: ETMStopModeRequest): Map<String, Any>
    @POST("v1/etm/advance-stop") suspend fun advanceStop(@Body request: ETMAdvanceStopRequest): ETMBusContext
    @POST("v1/etm/tickets") suspend fun issueTicket(@Body request: ETMTicketPurchaseRequest): ETMTicketReceipt
}

data class EtaResponse(val busId: String, val stopId: String, val etaMin: Double, val source: String, val confidence: Double)

fun Throwable.readableHttpError(fallback: String): String {
    if (this is retrofit2.HttpException) {
        val body = runCatching { response()?.errorBody()?.string() }.getOrNull().orEmpty()
        if (body.isNotBlank()) return "${code()} • $body"
    }
    return message ?: fallback
}
