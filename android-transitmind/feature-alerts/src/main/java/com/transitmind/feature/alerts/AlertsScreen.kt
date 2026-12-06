package com.transitmind.feature.alerts

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.transitmind.core.alerts.AlertPreferences
import com.transitmind.core.model.AlertEvent
import com.transitmind.core.repository.TransitRepository
import kotlinx.coroutines.launch

@Composable fun AlertsScreen(repo: TransitRepository, prefs: AlertPreferences) {
    var lessCrowded by remember { mutableStateOf(prefs.lessCrowded) }
    var approaching by remember { mutableStateOf(prefs.approaching) }
    var threshold by remember { mutableStateOf(prefs.threshold) }
    var events by remember { mutableStateOf<List<AlertEvent>>(emptyList()) }
    val scope=rememberCoroutineScope()
    Column(Modifier.fillMaxSize().padding(16.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Text("Alerts & subscriptions",style=MaterialTheme.typography.headlineSmall)
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text("Less crowded bus alerts");Switch(lessCrowded,{lessCrowded=it;prefs.lessCrowded=it})}
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text("Approaching low-crowd bus");Switch(approaching,{approaching=it;prefs.approaching=it})}
        Text("Alert when crowd is",style=MaterialTheme.typography.titleMedium)
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)){listOf("LOW","MEDIUM","HIGH").forEach{FilterChip(selected=threshold==it,onClick={threshold=it;prefs.threshold=it},label={Text(it)})}}
        Button(onClick={scope.launch{repo.subscribe(null,null,threshold,lessCrowded);events=repo.alertEvents()}}){Text("Save subscription & refresh")}
        if(events.isNotEmpty()) Text("Recent alerts",style=MaterialTheme.typography.titleMedium)
        events.take(5).forEach{e->Card{Column(Modifier.padding(12.dp)){Text(e.title);Text(e.body);Text(e.createdAt,style=MaterialTheme.typography.bodySmall)}}}
        Text("Push delivery uses FCM when a Firebase project is configured; the fake flavor shows demo alerts without a backend.",style=MaterialTheme.typography.bodySmall)
    }
}
