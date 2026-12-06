package com.transitmind.feature.settings

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.transitmind.core.network.BackendEndpointStore
import com.transitmind.core.network.MdnsStatus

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

    Column(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Text("Settings", style = MaterialTheme.typography.headlineSmall)
        Text("TransitMind • Stage 5 Android MVP")
        if (endpointStore != null) {
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Backend Connection (mDNS)", style = MaterialTheme.typography.titleMedium)
                    Text("Active URL: $activeUrl")
                    val statusText = when (val s = mdnsStatus) {
                        MdnsStatus.Idle -> if (manualUrl != null) "Manual override active" else "mDNS idle"
                        MdnsStatus.Searching -> "Searching for TransitMind backend on Wi-Fi…"
                        is MdnsStatus.Discovered -> "Discovered ${s.serviceName} at ${s.host}:${s.port}"
                        is MdnsStatus.Failed -> "mDNS error: ${s.reason}"
                    }
                    Text(statusText, style = MaterialTheme.typography.bodySmall)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (onRescanMdns != null) {
                            OutlinedButton(onClick = { onRescanMdns() }) { Text("Rescan mDNS") }
                        }
                        if (manualUrl != null) {
                            TextButton(onClick = {
                                endpointStore.setManualUrl(null)
                                onRescanMdns?.invoke()
                            }) { Text("Use Auto (mDNS)") }
                        }
                    }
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
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text("Save Backend URL") }
                }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("Large text")
            Switch(large, { large = it })
        }
        Text("Fresh < 60 s • Stale 60 s–5 min • Unavailable > 5 min")
        Text("Location is foreground-only. Approximate location is supported. User location is not uploaded by the app.")
        Text("Languages planned: English, Kannada and Hindi. Full localization arrives in the hardening phase.")
    }
}
