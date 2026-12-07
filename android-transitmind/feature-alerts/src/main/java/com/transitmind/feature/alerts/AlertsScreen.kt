package com.transitmind.feature.alerts

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.NotificationsActive
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.transitmind.core.alerts.AlertPreferences
import com.transitmind.core.model.AlertEvent
import com.transitmind.core.repository.TransitRepository
import com.transitmind.core.ui.*
import kotlinx.coroutines.launch

@Composable
fun AlertsScreen(repo: TransitRepository, prefs: AlertPreferences) {
    var lessCrowded by remember { mutableStateOf(prefs.lessCrowded) }
    var approaching by remember { mutableStateOf(prefs.approaching) }
    var threshold by remember { mutableStateOf(prefs.threshold) }
    var events by remember { mutableStateOf<List<AlertEvent>>(emptyList()) }
    var savedMsg by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 16.dp),
        contentPadding = PaddingValues(vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            SectionHeader("Alerts & Subscriptions", "Get notified when a less-crowded bus approaches your route.")
        }
        item {
            TransitCard {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Less crowded bus alerts", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                        Text("Notify when occupancy drops below threshold", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Switch(lessCrowded, { lessCrowded = it; prefs.lessCrowded = it })
                }
                HorizontalDivider(color = TransitColors.CardBorder)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Approaching low-crowd bus", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                        Text("Alert when a comfortable bus is nearby", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Switch(approaching, { approaching = it; prefs.approaching = it })
                }
                HorizontalDivider(color = TransitColors.CardBorder)
                Text("Alert when crowd is at or below", style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("LOW", "MEDIUM", "HIGH").forEach { level ->
                        FilterChip(
                            selected = threshold == level,
                            onClick = { threshold = level; prefs.threshold = level },
                            label = { Text(level) },
                        )
                    }
                }
                Button(
                    onClick = {
                        scope.launch {
                            runCatching {
                                repo.subscribe(null, null, threshold, lessCrowded)
                                events = repo.alertEvents()
                            }.onSuccess {
                                savedMsg = "Subscription saved • ${events.size} event(s)"
                            }.onFailure {
                                savedMsg = "Could not reach backend: ${it.message ?: "error"}"
                            }
                        }
                    },
                    modifier = Modifier.fillMaxWidth().height(48.dp),
                    shape = RoundedCornerShape(12.dp),
                ) {
                    Icon(Icons.Rounded.NotificationsActive, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Save subscription & refresh", fontWeight = FontWeight.SemiBold)
                }
                savedMsg?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = TransitColors.TealPrimary) }
            }
        }
        if (events.isNotEmpty()) {
            item { Text("Recent alerts", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold) }
            items(events.take(8)) { e ->
                TransitCard {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text(e.title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                        e.crowdLevel?.let { CrowdBadge(it) }
                    }
                    Text(e.body, style = MaterialTheme.typography.bodyMedium)
                    Text(e.createdAt, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}
