package com.transitmind.feature.settings
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable fun SettingsScreen() {
    var large by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize().padding(16.dp),verticalArrangement=Arrangement.spacedBy(14.dp)) {
        Text("Settings", style=MaterialTheme.typography.headlineSmall)
        Text("TransitMind • Stage 5 Android MVP")
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text("Large text");Switch(large,{large=it})}
        Text("Fresh < 60 s • Stale 60 s–5 min • Unavailable > 5 min")
        Text("Location is foreground-only. Approximate location is supported. User location is not uploaded by the app.")
        Text("Languages planned: English, Kannada and Hindi. Full localization arrives in the hardening phase.")
    }
}
