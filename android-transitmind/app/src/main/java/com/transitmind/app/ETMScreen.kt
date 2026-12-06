package com.transitmind.app

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.transitmind.core.network.*
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ETMScreen(api: TransitMindApi) {
    var buses by remember { mutableStateOf(emptyList<ETMBusContext>()) }
    var selectedBusId by remember { mutableStateOf("") }
    var destinationId by remember { mutableStateOf("") }
    var fareType by remember { mutableStateOf("FULL") }
    var passengersText by remember { mutableStateOf("1") }
    var expandedBus by remember { mutableStateOf(false) }
    var expandedDestination by remember { mutableStateOf(false) }
    var expandedFare by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("Connecting to live ETM service…") }
    var receipt by remember { mutableStateOf<ETMTicketReceipt?>(null) }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val selectedBus = buses.firstOrNull { it.vehicleId == selectedBusId } ?: buses.firstOrNull()
    val forwardStops = selectedBus?.let { bus ->
        val index = bus.stops.indexOfFirst { it.stopId == bus.currentStopId }
        if (index >= 0) bus.stops.drop(index + 1) else emptyList()
    } ?: emptyList()
    LaunchedEffect(Unit) {
        while (true) {
            runCatching { api.etmContext().buses }.onSuccess { fresh ->
                buses = fresh
                if (selectedBusId.isBlank() || fresh.none { it.vehicleId == selectedBusId }) selectedBusId = fresh.firstOrNull()?.vehicleId.orEmpty()
                status = if (fresh.isEmpty()) "Backend reached successfully, but it returned zero active ETM buses. Keep the simulator running in --interactive-etm mode and wait for its first stop update." else "Connected • ${fresh.size} active bus(es) • live data refreshed"
            }.onFailure { status = "Backend unavailable: ${it.message ?: "connection error"}" }
            delay(4000)
        }
    }
    LaunchedEffect(selectedBusId, selectedBus?.currentStopId) {
        // Keep the conductor's selected destination while it remains ahead of
        // the bus. Only choose a new default when the old one is no longer valid.
        if (forwardStops.none { it.stopId == destinationId }) {
            destinationId = forwardStops.firstOrNull()?.stopId.orEmpty()
        }
    }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Text("Electronic Ticket Machine", style = MaterialTheme.typography.headlineSmall)
        Text("Issue passenger tickets against the live bus. Ticket sales update the same occupancy ledger used by the map and desktop ETM.", style = MaterialTheme.typography.bodyMedium)
        Text("Backend: ${BuildConfig.API_BASE_URL}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.secondary)
        Card { Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("1 · Select bus", style = MaterialTheme.typography.titleMedium)
            ExposedDropdownMenuBox(expanded = expandedBus, onExpandedChange = { expandedBus = it }) {
                OutlinedTextField(value = selectedBus?.let { busTitle(it) } ?: "No active buses", onValueChange = {}, readOnly = true, label = { Text("Bus") }, trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expandedBus) }, modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth())
                ExposedDropdownMenu(expanded = expandedBus, onDismissRequest = { expandedBus = false }) { buses.forEach { b -> DropdownMenuItem(text = { Column { Text(busTitle(b)); Text("${directionName(b)} • now at ${b.currentStopName} (${b.currentStopId})", style = MaterialTheme.typography.bodySmall) } }, onClick = { selectedBusId = b.vehicleId; expandedBus = false }) } }
            }
            selectedBus?.let { b ->
                Text("Current boarding stop: ${b.currentStopName} (${b.currentStopId})")
                LinearProgressIndicator(progress = { (b.occupancy.toFloat() / b.capacity).coerceIn(0f, 1f) }, modifier = Modifier.fillMaxWidth())
                Text("Occupancy ${b.occupancy}/${b.capacity} • ${directionName(b)}", style = MaterialTheme.typography.labelLarge)
                Text("Platform switching mode", style = MaterialTheme.typography.labelMedium)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(
                        selected = b.stopMode != "MANUAL",
                        onClick = {
                            if (busy) return@FilterChip
                            busy = true
                            scope.launch {
                                runCatching {
                                    api.setStopMode(ETMStopModeRequest(b.vehicleId, "AUTO"))
                                    buses = api.etmContext().buses
                                }.onSuccess {
                                    status = "Switched ${b.vehicleId} to Auto (Time) stop progression."
                                }.onFailure {
                                    status = "Mode change failed: ${it.message ?: "error"}"
                                }
                                busy = false
                            }
                        },
                        label = { Text("Auto (Time)") },
                    )
                    FilterChip(
                        selected = b.stopMode == "MANUAL",
                        onClick = {
                            if (busy) return@FilterChip
                            busy = true
                            scope.launch {
                                runCatching {
                                    api.setStopMode(ETMStopModeRequest(b.vehicleId, "MANUAL"))
                                    buses = api.etmContext().buses
                                }.onSuccess {
                                    status = "Switched ${b.vehicleId} to Manual (Forward only) mode."
                                }.onFailure {
                                    status = "Mode change failed: ${it.message ?: "error"}"
                                }
                                busy = false
                            }
                        },
                        label = { Text("Manual (Forward)") },
                    )
                }
                if (b.stopMode == "MANUAL") {
                    val nextStop = forwardStops.firstOrNull()
                    OutlinedButton(
                        onClick = {
                            busy = true
                            scope.launch {
                                runCatching {
                                    val updated = api.advanceStop(ETMAdvanceStopRequest(b.vehicleId, "ANDROID-ETM"))
                                    buses = api.etmContext().buses
                                    updated
                                }.onSuccess { updated ->
                                    status = "Moved ${updated.vehicleId} forward to ${updated.currentStopName} (${updated.currentStopId})."
                                }.onFailure {
                                    status = "Cannot advance stop: ${it.readableHttpError("at terminal stop")}"
                                }
                                busy = false
                            }
                        },
                        enabled = !busy && nextStop != null,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(if (nextStop != null) "Next Stop → ${nextStop.name} (${nextStop.stopId})" else "At terminal stop (no forward stops)")
                    }
                }
            }
        } }
        Card { Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("2 · Passenger journey", style = MaterialTheme.typography.titleMedium)
            ExposedDropdownMenuBox(expanded = expandedDestination, onExpandedChange = { expandedDestination = it }) {
                val dest = forwardStops.firstOrNull { it.stopId == destinationId }
                OutlinedTextField(value = dest?.let { "${it.name} (${it.stopId})" } ?: "No forward destination", onValueChange = {}, readOnly = true, label = { Text("Destination") }, trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expandedDestination) }, modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth())
                ExposedDropdownMenu(expanded = expandedDestination, onDismissRequest = { expandedDestination = false }) { forwardStops.forEach { stop -> DropdownMenuItem(text = { Text("${stop.name} (${stop.stopId})") }, onClick = { destinationId = stop.stopId; expandedDestination = false }) } }
            }
            ExposedDropdownMenuBox(expanded = expandedFare, onExpandedChange = { expandedFare = it }) {
                OutlinedTextField(value = when (fareType) { "HALF" -> "Child / Half fare"; "PASS" -> "Pass holder"; "ZERO_FARE" -> "Zero fare"; else -> "Adult / Full fare" }, onValueChange = {}, readOnly = true, label = { Text("Fare category") }, trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expandedFare) }, modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth())
                ExposedDropdownMenu(expanded = expandedFare, onDismissRequest = { expandedFare = false }) { listOf("FULL" to "Adult / Full fare", "HALF" to "Child / Half fare", "PASS" to "Pass holder", "ZERO_FARE" to "Zero fare").forEach { (key, label) -> DropdownMenuItem(text = { Text(label) }, onClick = { fareType = key; expandedFare = false }) } }
            }
            OutlinedTextField(value = passengersText, onValueChange = { passengersText = it.filter(Char::isDigit).take(2) }, label = { Text("Passenger count (1–20)") }, modifier = Modifier.fillMaxWidth())
            val hops = if (selectedBus == null) 0 else {
                val from = selectedBus.stops.indexOfFirst { it.stopId == selectedBus.currentStopId }
                val to = selectedBus.stops.indexOfFirst { it.stopId == destinationId }
                if (from >= 0 && to > from) to - from else 0
            }
            val multiplier = when (fareType) { "FULL" -> 1.0; "HALF" -> .5; else -> 0.0 }
            val count = passengersText.toIntOrNull() ?: 0
            Text("Estimated fare: ₹${"%.2f".format(hops * 5.0 * multiplier * count)}", style = MaterialTheme.typography.titleMedium)
            Text("Demo fare policy: ₹5 per stop segment; half fare is 50%; passes and zero-fare tickets are free.", style = MaterialTheme.typography.bodySmall)
            Button(onClick = {
                val bus = selectedBus ?: return@Button
                if (count !in 1..20 || destinationId.isBlank()) { status = "Choose a forward destination and 1–20 passengers."; return@Button }
                busy = true; receipt = null
                scope.launch {
                    runCatching { api.issueTicket(ETMTicketPurchaseRequest(bus.vehicleId, destinationId, fareType, count, "ANDROID-ETM")) }
                        .onSuccess { receipt = it; status = "Ticket issued successfully • occupancy ${it.occupancy}/${it.capacity}" }
                        .onFailure { status = "Ticket not issued: ${it.message ?: "server rejected request"}" }
                    busy = false
                }
            }, enabled = !busy && selectedBus != null && forwardStops.isNotEmpty(), modifier = Modifier.fillMaxWidth()) { Text(if (busy) "Issuing…" else "Issue ticket") }
        } }
        Card { Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("3 · Ticket receipt", style = MaterialTheme.typography.titleMedium)
            val r = receipt
            if (r == null) Text("Receipt appears here after a successful ticket issue.") else {
                Text("✓ TICKET ISSUED", color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.titleMedium)
                Text("${r.fromStopName} → ${r.toStopName}")
                Text("${r.vehicleId} • ${r.passengers} passenger(s) • ${r.fareType}")
                Text("Total fare: ₹${"%.2f".format(r.totalFare)}", style = MaterialTheme.typography.titleLarge)
                Text("Occupancy: ${r.occupancy}/${r.capacity}")
                Text("Ticket ID: ${r.ticketId}", style = MaterialTheme.typography.bodySmall)
            }
        } }
        Text(status, color = if (status.startsWith("Ticket not")) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.secondary, style = MaterialTheme.typography.bodySmall)
    }
}

/** "BUS-02 • R1 • Tollygunge → Maidan": the stops list is already in the bus's own direction of travel. */
private fun busTitle(b: ETMBusContext): String {
    val from = b.stops.firstOrNull()?.name ?: b.routeName
    val to = b.stops.lastOrNull()?.name ?: ""
    return "${b.vehicleId} • ${b.routeId} • $from → $to"
}

private fun directionName(b: ETMBusContext) = if (b.direction == 1) "Up" else "Down"
