package com.transitmind.core.location

import android.annotation.SuppressLint
import android.content.Context
import com.google.android.gms.location.LocationServices
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume

class LocationProvider(context: Context) {
    private val client = LocationServices.getFusedLocationProviderClient(context)
    @SuppressLint("MissingPermission")
    suspend fun lastLocation(): Pair<Double,Double>? = suspendCancellableCoroutine { cont ->
        client.lastLocation.addOnSuccessListener { l -> cont.resume(l?.let{it.latitude to it.longitude}) }.addOnFailureListener { cont.resume(null) }
    }
}
