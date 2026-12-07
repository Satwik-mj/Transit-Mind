package com.transitmind.feature.map

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.DirectionsBus
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import com.transitmind.core.model.*
import com.transitmind.core.ui.TransitColors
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
    Box(Modifier.fillMaxSize()) {
        AndroidView(factory = { mapView }, modifier = Modifier.fillMaxSize(), update = { view ->
            view.getMapAsync { map -> if (map.style != null) drawMapContents(map, stops, buses, onBusClick) }
        })
        Surface(
            modifier = Modifier
                .align(Alignment.TopStart)
                .padding(14.dp),
            shape = RoundedCornerShape(24.dp),
            color = MaterialTheme.colorScheme.surface.copy(alpha = 0.95f),
            shadowElevation = 4.dp,
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Box(Modifier.size(9.dp).clip(CircleShape).background(TransitColors.CrowdLow))
                Icon(Icons.Rounded.DirectionsBus, contentDescription = null, tint = TransitColors.TealPrimary, modifier = Modifier.size(18.dp))
                Text(
                    "Live • ${buses.size} buses • ${stops.size} stops",
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.SemiBold,
                )
            }
        }
        Surface(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(12.dp),
            shape = RoundedCornerShape(14.dp),
            color = MaterialTheme.colorScheme.surface.copy(alpha = 0.92f),
            shadowElevation = 3.dp,
        ) {
            Text(
                "Tap any bus marker for live occupancy, ETA, and upcoming stop forecasts.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
            )
        }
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
