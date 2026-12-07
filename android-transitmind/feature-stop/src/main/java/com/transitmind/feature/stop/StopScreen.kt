package com.transitmind.feature.stop

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.DirectionsBus
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.transitmind.core.model.*
import com.transitmind.core.repository.TransitRepository
import com.transitmind.core.ui.*
import kotlinx.coroutines.delay

@Composable
fun StopScreen(repo: TransitRepository, stop: Stop, onBus: (Bus) -> Unit) {
    var buses by remember { mutableStateOf<List<Bus>>(emptyList()) }
    var typical by remember { mutableStateOf<List<TypicalCrowdPoint>>(emptyList()) }
    LaunchedEffect(stop.id) {
        runCatching { typical = repo.typical(stop.id) }
        while (true) {
            runCatching { buses = repo.busesAtStop(stop.id) }
            delay(5_000)
        }
    }
    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 16.dp),
        contentPadding = PaddingValues(vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            TransitCard {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(stop.name, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                        Text(
                            "Stop ${stop.id} • ${stop.distanceM?.toInt() ?: 0} m away",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Surface(color = TransitColors.TealContainer, shape = RoundedCornerShape(12.dp)) {
                        Text(
                            stop.id,
                            color = TransitColors.TealDark,
                            style = MaterialTheme.typography.labelLarge,
                            fontWeight = FontWeight.Bold,
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                        )
                    }
                }
            }
        }
        item { TypicalChart(typical) }
        item {
            Row(
                Modifier.fillMaxWidth().padding(top = 4.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Approaching buses", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Text("${buses.size} active", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        if (buses.isEmpty()) {
            item {
                TransitCard {
                    Text(
                        "No approaching buses are currently listed for this stop.",
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        items(buses) { b -> BusCard(b, onBus) }
    }
}

@Composable
private fun TypicalChart(points: List<TypicalCrowdPoint>) {
    val peak = points.maxByOrNull { it.crowdPct ?: 0.0 }
    TransitCard {
        Row(
            Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Rounded.Schedule, contentDescription = null, tint = TransitColors.TealPrimary, modifier = Modifier.size(18.dp))
                Text("Typical hourly crowd", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
            }
            Text(
                "Peak ${peak?.hour ?: 0}:00 (${peak?.crowdPct?.toInt() ?: 0}%)",
                style = MaterialTheme.typography.labelMedium,
                color = TransitColors.TealPrimary,
                fontWeight = FontWeight.SemiBold,
            )
        }
        if (points.isNotEmpty()) {
            Row(
                Modifier.fillMaxWidth().height(54.dp),
                horizontalArrangement = Arrangement.spacedBy(3.dp),
                verticalAlignment = Alignment.Bottom,
            ) {
                points.take(18).forEach { pt ->
                    val pct = ((pt.crowdPct ?: 0.0) / 100.0).toFloat().coerceIn(0.08f, 1f)
                    val barColor = when {
                        (pt.crowdPct ?: 0.0) >= 85 -> TransitColors.CrowdHigh
                        (pt.crowdPct ?: 0.0) >= 60 -> TransitColors.CrowdMedium
                        else -> TransitColors.TealPrimary
                    }
                    Box(
                        Modifier
                            .weight(1f)
                            .fillMaxHeight(pct)
                            .clip(RoundedCornerShape(topStart = 3.dp, topEnd = 3.dp))
                            .background(barColor.copy(alpha = 0.85f)),
                    )
                }
            }
        }
    }
}

@Composable
fun BusCard(b: Bus, onClick: (Bus) -> Unit) {
    TransitCard(onClick = { onClick(b) }) {
        Row(
            Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Rounded.DirectionsBus, contentDescription = null, tint = TransitColors.TealPrimary)
                Column {
                    Text(b.id, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Text(
                        if (b.direction == 1) "Up direction" else "Down direction",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            CrowdBadge(b.crowdLevel, b.crowdLabel)
        }
        OccupancyBar(b.occupancy, b.capacity, b.crowdLevel)
        Row(
            Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                "${b.occupancy}/${b.capacity} onboard (${b.crowdPct.toInt()}%)",
                style = MaterialTheme.typography.bodySmall,
                fontWeight = FontWeight.Medium,
            )
            Surface(color = TransitColors.TealContainer, shape = RoundedCornerShape(10.dp)) {
                Text(
                    "ETA ${b.etaMin.toInt()} min • ${formatArrivalClock(b.estimatedArrivalAt, b.etaMin)}",
                    color = TransitColors.TealDark,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                )
            }
        }
        Text(
            "Confidence ${(b.confidence * 100).toInt()}% • ${b.freshness} • ${b.crowdSource}",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}
