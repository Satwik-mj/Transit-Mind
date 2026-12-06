package com.transitmind.feature.map

import android.content.Context
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import com.transitmind.core.model.*
import org.maplibre.android.MapLibre
import org.maplibre.android.maps.MapView
import org.maplibre.android.maps.Style
import org.maplibre.android.camera.CameraPosition
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.annotations.MarkerOptions

@Composable
fun MapScreen(stops: List<Stop>, buses: List<Bus>, userLocation: Pair<Double,Double>?, onBusClick:(Bus)->Unit) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val mapView = remember { mapView(context, stops, buses, userLocation, onBusClick) }
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event -> when(event) { Lifecycle.Event.ON_START -> mapView.onStart(); Lifecycle.Event.ON_RESUME -> mapView.onResume(); Lifecycle.Event.ON_PAUSE -> mapView.onPause(); Lifecycle.Event.ON_STOP -> mapView.onStop(); else -> Unit } }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer); mapView.onDestroy() }
    }
    Column(Modifier.fillMaxSize()) {
        Box(Modifier.weight(1f)) {
            AndroidView(factory = { mapView }, modifier=Modifier.fillMaxSize(), update={ view ->
                view.getMapAsync { map -> if (map.style != null) drawMapContents(map, stops, buses, onBusClick) }
            })
            Surface(Modifier.padding(12.dp), tonalElevation=3.dp) { Text("Live buses • ${buses.size} nearby", Modifier.padding(10.dp)) }
        }
        Text("Map data requires an internet connection. Stops are shown from the selected demo dataset; bus markers use the latest simulator GPS coordinates when available.", style=MaterialTheme.typography.bodySmall, modifier=Modifier.padding(10.dp))
    }
}

private fun mapView(context: Context, stops:List<Stop>, buses:List<Bus>, userLocation:Pair<Double,Double>?, onBusClick:(Bus)->Unit):MapView {
    MapLibre.getInstance(context)
    val view=MapView(context)
    view.onCreate(null)
    view.getMapAsync { map ->
        map.setStyle(Style.Builder().fromUri("https://tiles.openfreemap.org/styles/liberty")) {
            val center=userLocation?.let{LatLng(it.first,it.second)} ?: stops.firstOrNull()?.let { LatLng(it.lat,it.lon) } ?: LatLng(22.5577,88.3450)
            map.cameraPosition=CameraPosition.Builder().target(center).zoom(12.5).build()
            drawMapContents(map, stops, buses, onBusClick)
        }
    }
    return view
}


private fun drawMapContents(
    map: org.maplibre.android.maps.MapLibreMap,
    stops: List<Stop>,
    buses: List<Bus>,
    onBusClick: (Bus) -> Unit,
) {
    map.removeAnnotations()
    stops.forEach { stop ->
        map.addMarker(MarkerOptions().position(LatLng(stop.lat, stop.lon)).title(stop.name))
    }
    buses.forEach { bus ->
        val lat = bus.latitude
        val lon = bus.longitude
        val position = if (lat != null && lon != null) {
            LatLng(lat, lon)
        } else {
            stops.firstOrNull { it.id == bus.currentStop }?.let { LatLng(it.lat, it.lon) }
        }
        if (position != null) {
            map.addMarker(
                MarkerOptions()
                    .position(position)
                    .title("${bus.id} • ${bus.crowdLabel}")
                    .snippet("${bus.crowdPct.toInt()}% full • ${if (bus.direction == 1) "Forward" else "Return"}")
            )
        }
    }
    map.setOnMarkerClickListener { marker ->
        val bus = buses.firstOrNull { marker.title?.startsWith(it.id) == true }
        bus?.let(onBusClick)
        bus != null
    }
}
