package com.transitmind.app

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.transitmind.core.network.*
import com.transitmind.core.ui.*
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ETMScreen(api: TransitMindApi, endpointStore: BackendEndpointStore? = null) {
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
    val activeUrl by (endpointStore?.activeBaseUrl?.collectAsState() ?: remember { mutableStateOf(BuildConfig.API_BASE_URL) })
    val selectedBus = buses.firstOrNull { it.vehicleId == selectedBusId } ?: buses.firstOrNull()
    val forwardStops = selectedBus?.let { bus ->
        val index = bus.stops.indexOfFirst { it.stopId == bus.currentStopId }
        if (index >= 0) bus.stops.drop(index + 1) else emptyList()
    } ?: emptyList()

    LaunchedEffect(Unit) {
        while (true) {
            runCatching { api.etmContext().buses }.onSuccess { fresh ->
                buses = fresh
                if (selectedBusId.isBlank() || fresh.none { it.vehicleId == selectedBusId }) {
                    selectedBusId = fresh.firstOrNull()?.vehicleId.orEmpty()
                }
                status = if (fresh.isEmpty()) {
                    "Backend reached, but zero active ETM buses. Start simulator in --interactive-etm mode."
                } else {
                    "Connected • ${fresh.size} active bus(es)"
                }
            }.onFailure { status = "Backend unavailable: ${it.message ?: "connection error"}" }
            delay(4000)
        }
    }

    LaunchedEffect(selectedBusId, selectedBus?.currentStopId) {
        if (forwardStops.none { it.stopId == destinationId }) {
            destinationId = forwardStops.firstOrNull()?.stopId.orEmpty()
        }
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        SectionHeader(
            "Conductor ETM",
            "Issue digital tickets synced with the live occupancy ledger • $activeUrl",
        )

        TransitCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Rounded.DirectionsBus, contentDescription = null, tint = TransitColors.TealPrimary)
                Text("1 · Select bus", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            }
            ExposedDropdownMenuBox(expanded = expandedBus, onExpandedChange = { expandedBus = it }) {
                OutlinedTextField(
                    value = selectedBus?.let { busTitle(it) } ?: "No active buses",
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Bus") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expandedBus) },
                    modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth(),
                )
                ExposedDropdownMenu(expanded = expandedBus, onDismissRequest = { expandedBus = false }) {
                    buses.forEach { b ->
                        DropdownMenuItem(
                            text = {
                                Column {
                                    Text(busTitle(b), fontWeight = FontWeight.SemiBold)
                                    Text("${directionName(b)} • at ${b.currentStopName} (${b.currentStopId})", style = MaterialTheme.typography.bodySmall)
                                }
                            },
                            onClick = { selectedBusId = b.vehicleId; expandedBus = false },
                        )
                    }
                }
            }
            selectedBus?.let { b ->
                val isHighAlert = b.capacity > 0 && b.occupancy > b.capacity * 0.90
                val crowdLvl = when {
                    isHighAlert -> "HIGH"
                    b.occupancy >= b.capacity * 0.6 -> "MEDIUM"
                    else -> "LOW"
                }
                Surface(color = TransitColors.TealContainer, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                    Row(Modifier.padding(12.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Column {
                            Text("Boarding Stop", style = MaterialTheme.typography.labelSmall, color = TransitColors.TealDark)
                            Text("${b.currentStopName} (${b.currentStopId})", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = TransitColors.TealDark)
                        }
                        CrowdBadge(crowdLvl, if (isHighAlert) "HIGH • ${b.occupancy}/${b.capacity}" else "${b.occupancy}/${b.capacity}")
                    }
                }
                OccupancyBar(b.occupancy, b.capacity, crowdLvl)
                if (isHighAlert) {
                    Surface(color = TransitColors.CrowdHighBg, shape = RoundedCornerShape(10.dp), modifier = Modifier.fillMaxWidth()) {
                        Text(
                            if (b.occupancy > b.capacity) {
                                "HIGH CROWD ALERT • ${b.occupancy}/${b.capacity} (Over capacity — tickets still allowed)"
                            } else {
                                "HIGH CROWD ALERT • ${b.occupancy}/${b.capacity} (>90% capacity)"
                            },
                            color = TransitColors.CrowdHigh,
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.SemiBold,
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                        )
                    }
                }
                Text("Direction: ${directionName(b)} • Platform switching:", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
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
                                    status = "Mode change failed: ${it.readableHttpError("error")}"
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
                                    status = "Mode change failed: ${it.readableHttpError("error")}"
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
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Text(if (nextStop != null) "Next Stop → ${nextStop.name} (${nextStop.stopId})" else "At terminal stop (no forward stops)")
                    }
                }
            }
        }

        TransitCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Rounded.ConfirmationNumber, contentDescription = null, tint = TransitColors.TealPrimary)
                Text("2 · Passenger journey", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            }
            ExposedDropdownMenuBox(expanded = expandedDestination, onExpandedChange = { expandedDestination = it }) {
                val dest = forwardStops.firstOrNull { it.stopId == destinationId }
                OutlinedTextField(
                    value = dest?.let { "${it.name} (${it.stopId})" } ?: "No forward destination",
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Destination") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expandedDestination) },
                    modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth(),
                )
                ExposedDropdownMenu(expanded = expandedDestination, onDismissRequest = { expandedDestination = false }) {
                    forwardStops.forEach { stop ->
                        DropdownMenuItem(text = { Text("${stop.name} (${stop.stopId})") }, onClick = { destinationId = stop.stopId; expandedDestination = false })
                    }
                }
            }
            ExposedDropdownMenuBox(expanded = expandedFare, onExpandedChange = { expandedFare = it }) {
                OutlinedTextField(
                    value = when (fareType) { "HALF" -> "Child / Half fare"; "PASS" -> "Pass holder"; "ZERO_FARE" -> "Zero fare"; else -> "Adult / Full fare" },
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Fare category") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expandedFare) },
                    modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth(),
                )
                ExposedDropdownMenu(expanded = expandedFare, onDismissRequest = { expandedFare = false }) {
                    listOf("FULL" to "Adult / Full fare", "HALF" to "Child / Half fare", "PASS" to "Pass holder", "ZERO_FARE" to "Zero fare").forEach { (key, label) ->
                        DropdownMenuItem(text = { Text(label) }, onClick = { fareType = key; expandedFare = false })
                    }
                }
            }
            val count = passengersText.toIntOrNull() ?: 1
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = passengersText,
                    onValueChange = { passengersText = it.filter(Char::isDigit).take(2) },
                    label = { Text("Passengers (1–20)") },
                    modifier = Modifier.weight(1f),
                )
                FilledTonalIconButton(onClick = { passengersText = (count - 1).coerceAtLeast(1).toString() }) {
                    Icon(Icons.Rounded.Remove, contentDescription = "Decrease")
                }
                FilledTonalIconButton(onClick = { passengersText = (count + 1).coerceAtMost(20).toString() }) {
                    Icon(Icons.Rounded.Add, contentDescription = "Increase")
                }
            }
            val hops = if (selectedBus == null) 0 else {
                val from = selectedBus.stops.indexOfFirst { it.stopId == selectedBus.currentStopId }
                val to = selectedBus.stops.indexOfFirst { it.stopId == destinationId }
                if (from >= 0 && to > from) to - from else 0
            }
            val multiplier = when (fareType) { "FULL" -> 1.0; "HALF" -> .5; else -> 0.0 }
            val activeCount = passengersText.toIntOrNull() ?: 0
            Surface(color = MaterialTheme.colorScheme.surfaceVariant, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                Row(Modifier.padding(12.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("Total Fare ($hops segment${if (hops == 1) "" else "s"})", style = MaterialTheme.typography.bodyMedium)
                    Text("₹${"%.2f".format(hops * 5.0 * multiplier * activeCount)}", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold, color = TransitColors.TealPrimary)
                }
            }
            Button(
                onClick = {
                    val bus = selectedBus ?: return@Button
                    if (activeCount !in 1..20 || destinationId.isBlank()) {
                        status = "Choose a forward destination and 1–20 passengers."
                        return@Button
                    }
                    busy = true
                    receipt = null
                    scope.launch {
                        runCatching { api.issueTicket(ETMTicketPurchaseRequest(bus.vehicleId, destinationId, fareType, activeCount, "ANDROID-ETM")) }
                            .onSuccess { receipt = it; status = "Ticket issued successfully • occupancy ${it.occupancy}/${it.capacity}" }
                            .onFailure { status = "Ticket not issued: ${it.readableHttpError("server rejected request")}" }
                        busy = false
                    }
                },
                enabled = !busy && selectedBus != null && forwardStops.isNotEmpty(),
                modifier = Modifier.fillMaxWidth().height(48.dp),
                shape = RoundedCornerShape(12.dp),
            ) { Text(if (busy) "Issuing…" else "Issue Ticket", fontWeight = FontWeight.SemiBold) }
        }

        TransitCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Rounded.ReceiptLong, contentDescription = null, tint = TransitColors.TealPrimary)
                Text("3 · Digital receipt", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            }
            val r = receipt
            if (r == null) {
                Text("Receipt appears here after issuing a ticket.", color = MaterialTheme.colorScheme.onSurfaceVariant)
            } else {
                Surface(color = TransitColors.CrowdLowBg, shape = RoundedCornerShape(10.dp)) {
                    Text(
                        "✓ TICKET ISSUED",
                        color = TransitColors.CrowdLow,
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                    )
                }
                Text("${r.fromStopName} → ${r.toStopName}", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Text("${r.vehicleId} • ${r.passengers} passenger(s) • ${r.fareType}")
                Text("₹${"%.2f".format(r.totalFare)}", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold, color = TransitColors.TealPrimary)
                Text("Occupancy: ${r.occupancy}/${r.capacity} • ID: ${r.ticketId.take(12).uppercase()}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }

        Text(
            status,
            color = if (status.startsWith("Ticket not") || status.startsWith("Cannot") || status.startsWith("Backend unavailable")) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
            style = MaterialTheme.typography.bodySmall,
        )
    }
}

private fun busTitle(b: ETMBusContext): String {
    val from = b.stops.firstOrNull()?.name ?: b.routeName
    val to = b.stops.lastOrNull()?.name ?: ""
    return "${b.vehicleId} • ${b.routeId} • $from → $to"
}

private fun directionName(b: ETMBusContext) = if (b.direction == 1) "Up" else "Down"
