package com.transitmind.feature.journey

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.transitmind.core.model.*
import com.transitmind.core.repository.TransitRepository
import kotlinx.coroutines.launch

@Composable
fun JourneyScreen(repo: TransitRepository, stops: List<Stop>, onBus: (Bus) -> Unit) {
    var origin by remember { mutableStateOf("S01") }
    var destination by remember { mutableStateOf("S08") }
    var preference by remember { mutableStateOf("BALANCED") }
    var results by remember { mutableStateOf<List<JourneyOption>>(emptyList()) }
    var recommendation by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    val names = remember(stops) { stops.associate { it.id to it.name } }
    Column(Modifier.fillMaxSize().padding(16.dp), verticalArrangement=Arrangement.spacedBy(10.dp)) {
        Text("Journey search", style=MaterialTheme.typography.headlineSmall)
        Text("Pick where you board and where you are going. Only direct services in the correct direction are returned.", style=MaterialTheme.typography.bodySmall)
        StopPicker("Origin stop", origin, stops) { origin = it }
        StopPicker("Destination stop", destination, stops) { destination = it }
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            FilterChip(selected=preference=="BALANCED",onClick={preference="BALANCED"},label={Text("Balanced")})
            FilterChip(selected=preference=="FASTEST",onClick={preference="FASTEST"},label={Text("Fastest")})
            FilterChip(selected=preference=="MAX_COMFORT",onClick={preference="MAX_COMFORT"},label={Text("Least crowded")})
        }
        Button(enabled=!loading,onClick={scope.launch { loading=true; error=null; runCatching { repo.journey(origin,destination,preference) }.onSuccess { results=it.options; recommendation=it.recommendation }.onFailure { error=it.message ?: "Search failed" }; loading=false }},modifier=Modifier.fillMaxWidth()) { Text(if(loading) "Searching…" else "Find buses") }
        recommendation?.let { Card { Text(it,Modifier.padding(14.dp)) } }
        error?.let { Text(it,color=MaterialTheme.colorScheme.error) }
        LazyColumn(verticalArrangement=Arrangement.spacedBy(8.dp)) {
            items(results) { option -> JourneyOptionCard(option,names,onBus) }
        }
    }
}

/** Read-only dropdown listing every stop as "Name (CODE)". */
@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun StopPicker(label: String, selectedId: String, stops: List<Stop>, onSelect: (String) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    val selected = stops.firstOrNull { it.id == selectedId }
    ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = it }) {
        OutlinedTextField(
            value = selected?.let { "${it.name} (${it.id})" } ?: selectedId,
            onValueChange = {}, readOnly = true, label = { Text(label) },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded) },
            modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth(),
        )
        ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            stops.forEach { stop ->
                DropdownMenuItem(text = { Text("${stop.name} (${stop.id})") }, onClick = { onSelect(stop.id); expanded = false })
            }
        }
    }
}

@Composable private fun JourneyOptionCard(o: JourneyOption, names: Map<String, String>, onClick:(Bus)->Unit) {
    val p=o.boardingPrediction
    Card(onClick={onClick(o.bus)}) {
        Column(Modifier.padding(14.dp),verticalArrangement=Arrangement.spacedBy(5.dp)) {
            Text("${o.bus.id} • ${if(o.bus.direction==1) "Up" else "Down"}",style=MaterialTheme.typography.titleMedium)
            Text("Now at ${stopLabel(o.bus.currentStop,names)}",style=MaterialTheme.typography.bodySmall)
            o.recommendation?.let { Text(it, style=MaterialTheme.typography.bodySmall) }
            Text("ETA ${o.bus.etaMin.toInt()} min • ${p?.crowdPct?.toInt() ?: o.bus.crowdPct.toInt()}% full at ${p?.forStop?.let { stopLabel(it,names) } ?: "boarding stop"}")
            Text(p?.crowdLevel?.let(::label) ?: o.bus.crowdLabel)
            Text("Confidence ${((p?.confidence ?: o.bus.confidence)*100).toInt()}% • ${o.bus.freshness}",style=MaterialTheme.typography.bodySmall)
            if(o.routePredictions.isNotEmpty()) {
                Text("Along route:",style=MaterialTheme.typography.bodySmall)
                o.routePredictions.take(4).forEach { Text("• ${stopLabel(it.forStop,names)} — ${it.crowdPct.toInt()}%",style=MaterialTheme.typography.bodySmall) }
            }
        }
    }
}
private fun label(level:String)=when(level){"LOW"->"Seats likely";"MEDIUM"->"Standing";"HIGH"->"Very crowded";"FULL"->"Full";else->level}
