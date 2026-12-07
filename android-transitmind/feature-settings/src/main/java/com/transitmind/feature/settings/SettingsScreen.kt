package com.transitmind.feature.settings

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.transitmind.core.network.BackendEndpointStore
import com.transitmind.core.network.MdnsStatus
import com.transitmind.core.ui.*

@Composable
fun SettingsScreen(
    endpointStore: BackendEndpointStore? = null,
    onRescanMdns: (() -> Unit)? = null,
) {
    var large by remember { mutableStateOf(false) }
    val activeUrl by (endpointStore?.activeBaseUrl?.collectAsState() ?: remember { mutableStateOf("Fake/Local") })
    val mdnsStatus by (endpointStore?.mdnsStatus?.collectAsState() ?: remember { mutableStateOf<MdnsStatus>(MdnsStatus.Idle) })
    val manualUrl by (endpointStore?.manualUrl?.collectAsState() ?: remember { mutableStateOf<String?>(null) })
    var urlInput by remember(manualUrl) { mutableStateOf(manualUrl.orEmpty()) }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        SectionHeader("Settings", "Backend discovery, display preferences, and data freshness.")

        if (endpointStore != null) {
            TransitCard {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.Rounded.Wifi, contentDescription = null, tint = TransitColors.TealPrimary)
                    Text("Backend Connection (mDNS)", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                }
                val dotColor = when (mdnsStatus) {
                    is MdnsStatus.Discovered -> TransitColors.CrowdLow
                    MdnsStatus.Searching -> TransitColors.CrowdMedium
                    is MdnsStatus.Failed -> TransitColors.CrowdFull
                    MdnsStatus.Idle -> TransitColors.MutedText
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Box(Modifier.size(9.dp).clip(CircleShape).background(dotColor))
                    Text(activeUrl, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
                }
                val statusText = when (val s = mdnsStatus) {
                    MdnsStatus.Idle -> if (manualUrl != null) "Manual override active" else "mDNS idle"
                    MdnsStatus.Searching -> "Searching for TransitMind backend on Wi-Fi…"
                    is MdnsStatus.Discovered -> "Discovered ${s.serviceName} at ${s.host}:${s.port}"
                    is MdnsStatus.Failed -> "mDNS error: ${s.reason}"
                }
                Text(statusText, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (onRescanMdns != null) {
                        OutlinedButton(onClick = { onRescanMdns() }, shape = RoundedCornerShape(10.dp)) {
                            Icon(Icons.Rounded.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Rescan mDNS")
                        }
                    }
                    if (manualUrl != null) {
                        TextButton(onClick = {
                            endpointStore.setManualUrl(null)
                            onRescanMdns?.invoke()
                        }) { Text("Use Auto (mDNS)") }
                    }
                }
                HorizontalDivider(color = TransitColors.CardBorder)
                OutlinedTextField(
                    value = urlInput,
                    onValueChange = { urlInput = it },
                    label = { Text("Manual backend URL (optional)") },
                    placeholder = { Text("http://192.168.1.10:8000") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Button(
                    onClick = { endpointStore.setManualUrl(urlInput.ifBlank { null }) },
                    modifier = Modifier.fillMaxWidth().height(46.dp),
                    shape = RoundedCornerShape(12.dp),
                ) { Text("Save Backend URL", fontWeight = FontWeight.SemiBold) }
            }
        }

        TransitCard {
            Text("Display & Freshness", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Large text")
                Switch(large, { large = it })
            }
            HorizontalDivider(color = TransitColors.CardBorder)
            Text("Fresh < 60 s • Stale 60 s–5 min • Unavailable > 5 min", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text("Location is foreground-only and is never uploaded by the app.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text("TransitMind • Stage 5 Android MVP", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}
