package com.transitmind.feature.stop

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import kotlinx.coroutines.delay
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.transitmind.core.model.*
import com.transitmind.core.repository.TransitRepository

@Composable
fun StopScreen(repo:TransitRepository, stop:Stop, onBus:(Bus)->Unit) {
    var buses by remember { mutableStateOf<List<Bus>>(emptyList()) }
    var typical by remember { mutableStateOf<List<TypicalCrowdPoint>>(emptyList()) }
    LaunchedEffect(stop.id) {
        typical=repo.typical(stop.id)
        while (true) {
            runCatching { buses=repo.busesAtStop(stop.id) }
            delay(5_000)
        }
    }
    LazyColumn(Modifier.fillMaxSize().padding(16.dp), verticalArrangement=Arrangement.spacedBy(12.dp)) {
        item { Text(stop.name, style=MaterialTheme.typography.headlineSmall); Text("${stop.id} • ${stop.distanceM?.toInt() ?: 0} m away • typical crowd by hour") }
        item { TypicalChart(typical) }
        item { Text("Buses serving this stop", style=MaterialTheme.typography.titleLarge) }
        if (buses.isEmpty()) item { Text("No approaching demo buses are currently listed for this stop.", color=MaterialTheme.colorScheme.onSurfaceVariant) }
        items(buses) { b -> BusCard(b,onBus) }
    }
}

@Composable private fun TypicalChart(points:List<TypicalCrowdPoint>) {
    val peak=points.maxByOrNull{it.crowdPct?:0.0}
    Card { Column(Modifier.padding(12.dp)) { Text("Today’s typical crowd"); Text("Peak around ${peak?.hour ?: 0}:00 • ${peak?.crowdPct?.toInt() ?: 0}%") } }
}
@Composable fun BusCard(b:Bus,onClick:(Bus)->Unit) {
    Card(onClick={onClick(b)}) { Column(Modifier.padding(14.dp)) { Text(b.id, style=MaterialTheme.typography.titleMedium); Text("${b.etaMin.toInt()} min • ${b.crowdLabel}"); Text("${b.crowdPct.toInt()}% full • confidence ${(b.confidence*100).toInt()}%"); Text("${b.freshness} • ${b.crowdSource}") } }
}
