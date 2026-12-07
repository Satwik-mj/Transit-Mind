package com.transitmind.feature.journey

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.DirectionsBus
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.SwapVert
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.transitmind.core.model.*
import com.transitmind.core.repository.TransitRepository
import com.transitmind.core.ui.*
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

    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 16.dp),
        contentPadding = PaddingValues(vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            SectionHeader(
                "Plan Journey",
                "Find direct buses in your direction ranked by comfort, speed, or balance.",
            )
        }
        item {
            TransitCard {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        StopPicker("Origin stop", origin, stops) { origin = it }
                        StopPicker("Destination stop", destination, stops) { destination = it }
                    }
                    FilledTonalIconButton(onClick = { val tmp = origin; origin = destination; destination = tmp }) {
                        Icon(Icons.Rounded.SwapVert, contentDescription = "Swap stops")
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = preference == "BALANCED", onClick = { preference = "BALANCED" }, label = { Text("Balanced") })
                    FilterChip(selected = preference == "FASTEST", onClick = { preference = "FASTEST" }, label = { Text("Fastest") })
                    FilterChip(selected = preference == "MAX_COMFORT", onClick = { preference = "MAX_COMFORT" }, label = { Text("Least crowded") })
                }
                Button(
                    enabled = !loading,
                    onClick = {
                        scope.launch {
                            loading = true
                            error = null
                            runCatching { repo.journey(origin, destination, preference) }
                                .onSuccess { results = it.options; recommendation = it.recommendation }
                                .onFailure { error = it.message ?: "Search failed" }
                            loading = false
                        }
                    },
                    modifier = Modifier.fillMaxWidth().height(48.dp),
                    shape = RoundedCornerShape(12.dp),
                ) {
                    Icon(Icons.Rounded.Search, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(if (loading) "Searching…" else "Find buses", fontWeight = FontWeight.SemiBold)
                }
            }
        }
        recommendation?.let { rec ->
            item {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(containerColor = TransitColors.TealContainer),
                ) {
                    Text(
                        rec,
                        modifier = Modifier.padding(14.dp),
                        color = TransitColors.TealDark,
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.Medium,
                    )
                }
            }
        }
        error?.let { err ->
            item {
                Text(err, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
            }
        }
        items(results) { option -> JourneyOptionCard(option, names, onBus) }
    }
}

/** Read-only dropdown listing every stop as "Name (CODE)". */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun StopPicker(label: String, selectedId: String, stops: List<Stop>, onSelect: (String) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    val selected = stops.firstOrNull { it.id == selectedId }
    ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = it }) {
        OutlinedTextField(
            value = selected?.let { "${it.name} (${it.id})" } ?: selectedId,
            onValueChange = {},
            readOnly = true,
            label = { Text(label) },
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

@Composable
private fun JourneyOptionCard(o: JourneyOption, names: Map<String, String>, onClick: (Bus) -> Unit) {
    val p = o.boardingPrediction
    val crowdLvl = p?.crowdLevel ?: o.bus.crowdLevel
    TransitCard(onClick = { onClick(o.bus) }) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Rounded.DirectionsBus, contentDescription = null, tint = TransitColors.TealPrimary)
                Column {
                    Text("${o.bus.id} • ${if (o.bus.direction == 1) "Up" else "Down"}", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Text("Now at ${stopLabel(o.bus.currentStop, names)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            CrowdBadge(crowdLvl, label(crowdLvl))
        }
        OccupancyBar(o.bus.occupancy, o.bus.capacity, crowdLvl)
        o.recommendation?.let {
            Text(it, style = MaterialTheme.typography.bodySmall, color = TransitColors.TealPrimary, fontWeight = FontWeight.Medium)
        }
        Text(
            "Board ${formatArrivalClock(o.bus.estimatedArrivalAt, o.bus.etaMin)} (${o.bus.etaMin.toInt()} min)" +
                (o.destinationEtaMin?.let { " → Drop ${formatArrivalClock(o.estimatedDestinationArrivalAt, it)} (${it.toInt()} min)" } ?: ""),
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.SemiBold,
            color = TransitColors.TealPrimary,
        )
        Text(
            "${p?.crowdPct?.toInt() ?: o.bus.crowdPct.toInt()}% full at ${p?.forStop?.let { stopLabel(it, names) } ?: "boarding stop"}",
            style = MaterialTheme.typography.bodySmall,
        )
        Text(
            "Confidence ${((p?.confidence ?: o.bus.confidence) * 100).toInt()}% • ${o.bus.freshness}",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        if (o.routePredictions.isNotEmpty()) {
            HorizontalDivider(color = TransitColors.CardBorder)
            Text("Upcoming stops", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
            o.routePredictions.take(4).forEach {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("• ${stopLabel(it.forStop, names)}", style = MaterialTheme.typography.bodySmall)
                    Text("${it.crowdPct.toInt()}%", style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.SemiBold)
                }
            }
        }
    }
}

private fun label(level: String) = when (level) {
    "LOW" -> "Seats likely"
    "MEDIUM" -> "Standing"
    "HIGH" -> "Very crowded"
    "FULL" -> "Full"
    else -> level
}
