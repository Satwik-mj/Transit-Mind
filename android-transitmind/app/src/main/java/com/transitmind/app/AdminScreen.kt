package com.transitmind.app

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Logout
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import com.transitmind.core.network.*
import com.transitmind.core.ui.*
import kotlinx.coroutines.launch

@Composable
fun AdminScreen(api: TransitMindApi, endpointStore: BackendEndpointStore? = null) {
    var adminToken by remember { mutableStateOf<String?>(null) }
    var adminUser by remember { mutableStateOf("") }
    var selectedTab by remember { mutableIntStateOf(0) }
    val scope = rememberCoroutineScope()

    val token = adminToken
    if (token == null) {
        AdminLoginGate(
            api = api,
            onAuthenticated = { newToken, user ->
                adminToken = newToken
                adminUser = user
            },
        )
        return
    }

    Column(Modifier.fillMaxSize()) {
        Surface(color = TransitColors.CardBg, tonalElevation = 1.dp) {
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.Rounded.AdminPanelSettings, contentDescription = null, tint = TransitColors.TealPrimary)
                    Column {
                        Text("Admin Console", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Text("Signed in as $adminUser", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                OutlinedButton(
                    onClick = {
                        val current = adminToken
                        adminToken = null
                        if (current != null) {
                            scope.launch { runCatching { api.adminLogout(current) } }
                        }
                    },
                    shape = RoundedCornerShape(10.dp),
                ) {
                    Icon(Icons.AutoMirrored.Rounded.Logout, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Lock")
                }
            }
        }
        PrimaryTabRow(selectedTabIndex = selectedTab) {
            Tab(selected = selectedTab == 0, onClick = { selectedTab = 0 }, text = { Text("ETM Panel") })
            Tab(selected = selectedTab == 1, onClick = { selectedTab = 1 }, text = { Text("Fleet & Reset") })
        }
        when (selectedTab) {
            0 -> ETMScreen(api, endpointStore)
            else -> AdminFleetControlPanel(
                api = api,
                token = token,
                onUnauthorized = { adminToken = null },
            )
        }
    }
}

@Composable
private fun AdminLoginGate(
    api: TransitMindApi,
    onAuthenticated: (String, String) -> Unit,
) {
    var username by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var showPassword by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.Center,
    ) {
        TransitCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Surface(color = TransitColors.TealContainer, shape = RoundedCornerShape(12.dp)) {
                    Icon(
                        Icons.Rounded.Lock,
                        contentDescription = null,
                        tint = TransitColors.TealDark,
                        modifier = Modifier.padding(10.dp),
                    )
                }
                Column {
                    Text("Admin Access", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    Text("Sign in to open the ETM & Fleet Control console", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            OutlinedTextField(
                value = username,
                onValueChange = { username = it; error = null },
                label = { Text("Admin ID") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = password,
                onValueChange = { password = it; error = null },
                label = { Text("Password") },
                singleLine = true,
                visualTransformation = if (showPassword) VisualTransformation.None else PasswordVisualTransformation(),
                trailingIcon = {
                    IconButton(onClick = { showPassword = !showPassword }) {
                        Icon(
                            if (showPassword) Icons.Rounded.VisibilityOff else Icons.Rounded.Visibility,
                            contentDescription = "Toggle password",
                        )
                    }
                },
                modifier = Modifier.fillMaxWidth(),
            )
            error?.let {
                Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
            Button(
                onClick = {
                    if (username.isBlank() || password.isBlank()) {
                        error = "Enter both Admin ID and password."
                        return@Button
                    }
                    busy = true
                    error = null
                    scope.launch {
                        runCatching { api.adminLogin(AdminLoginRequest(username.trim(), password)) }
                            .onSuccess { res -> onAuthenticated(res.token, res.username) }
                            .onFailure { error = it.readableHttpError("Invalid credentials or backend offline") }
                        busy = false
                    }
                },
                enabled = !busy,
                modifier = Modifier.fillMaxWidth().height(48.dp),
                shape = RoundedCornerShape(12.dp),
            ) {
                Text(if (busy) "Signing in…" else "Sign In", fontWeight = FontWeight.SemiBold)
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AdminFleetControlPanel(
    api: TransitMindApi,
    token: String,
    onUnauthorized: () -> Unit,
) {
    var overview by remember { mutableStateOf<AdminOverviewResponse?>(null) }
    var selectedBusId by remember { mutableStateOf("") }
    var selectedStopId by remember { mutableStateOf("") }
    var selectedDirection by remember { mutableIntStateOf(1) }
    var selectedStopMode by remember { mutableStateOf("MANUAL") }
    var resetOccupancy by remember { mutableStateOf(false) }
    var occupancyInput by remember { mutableStateOf("0") }
    var busExpanded by remember { mutableStateOf(false) }
    var stopExpanded by remember { mutableStateOf(false) }
    var confirmReset by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("Loading fleet state…") }
    val scope = rememberCoroutineScope()

    fun handleFailure(err: Throwable) {
        val msg = err.readableHttpError("Request failed")
        if (msg.startsWith("401")) onUnauthorized()
        status = msg
    }

    suspend fun refreshOverview() {
        runCatching { api.adminOverview(token) }.onSuccess { data ->
            overview = data
            val bus = data.buses.firstOrNull { it.vehicleId == selectedBusId } ?: data.buses.firstOrNull()
            if (bus != null && selectedBusId.isBlank()) {
                selectedBusId = bus.vehicleId
                selectedStopId = bus.currentStopId
                selectedDirection = bus.direction
                selectedStopMode = bus.stopMode
                occupancyInput = bus.occupancy.toString()
            }
            status = "Fleet synced • ${data.activeBuses}/${data.totalBuses} active"
        }.onFailure { handleFailure(it) }
    }

    LaunchedEffect(token) { refreshOverview() }

    val buses = overview?.buses.orEmpty()
    val selectedBus = buses.firstOrNull { it.vehicleId == selectedBusId } ?: buses.firstOrNull()
    val routeStops = remember(selectedBus?.vehicleId, selectedDirection) {
        val raw = selectedBus?.stops.orEmpty()
        if (selectedBus != null && selectedBus.direction != selectedDirection) raw.reversed() else raw
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        TransitCard {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Emulator & System Control", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                IconButton(onClick = { scope.launch { refreshOverview() } }) {
                    Icon(Icons.Rounded.Refresh, contentDescription = "Refresh")
                }
            }
            overview?.let { ov ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatTile("Active", "${ov.activeBuses}/${ov.totalBuses}", Modifier.weight(1f))
                    StatTile("Onboard", "${ov.totalOccupancy}/${ov.totalCapacity}", Modifier.weight(1f))
                    StatTile("High Alerts", "${ov.highCrowdCount}", Modifier.weight(1f))
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(
                    onClick = { confirmReset = true },
                    enabled = !busy,
                    colors = ButtonDefaults.buttonColors(containerColor = TransitColors.CrowdFull),
                    modifier = Modifier.weight(1f),
                    shape = RoundedCornerShape(10.dp),
                ) {
                    Icon(Icons.Rounded.RestartAlt, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Reset Emulator")
                }
                OutlinedButton(
                    onClick = {
                        busy = true
                        scope.launch {
                            runCatching { api.adminClearAlerts(token); refreshOverview() }
                                .onSuccess { status = "Cleared alert history." }
                                .onFailure { handleFailure(it) }
                            busy = false
                        }
                    },
                    enabled = !busy,
                    modifier = Modifier.weight(1f),
                    shape = RoundedCornerShape(10.dp),
                ) { Text("Clear Alerts") }
            }
        }

        TransitCard {
            Text("Change Bus Position & Mode", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            ExposedDropdownMenuBox(expanded = busExpanded, onExpandedChange = { busExpanded = it }) {
                OutlinedTextField(
                    value = selectedBus?.let { "${it.vehicleId} • ${it.routeId} (${it.currentStopName})" } ?: "Select bus",
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Bus") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(busExpanded) },
                    modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth(),
                )
                ExposedDropdownMenu(expanded = busExpanded, onDismissRequest = { busExpanded = false }) {
                    buses.forEach { b ->
                        DropdownMenuItem(
                            text = { Text("${b.vehicleId} • ${b.routeId} • ${b.currentStopName} (${b.occupancy}/${b.capacity})") },
                            onClick = {
                                selectedBusId = b.vehicleId
                                selectedStopId = b.currentStopId
                                selectedDirection = b.direction
                                selectedStopMode = b.stopMode
                                occupancyInput = b.occupancy.toString()
                                busExpanded = false
                            },
                        )
                    }
                }
            }
            ExposedDropdownMenuBox(expanded = stopExpanded, onExpandedChange = { stopExpanded = it }) {
                val chosenStop = routeStops.firstOrNull { it.stopId == selectedStopId } ?: routeStops.firstOrNull()
                OutlinedTextField(
                    value = chosenStop?.let { "${it.name} (${it.stopId})" } ?: selectedStopId,
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Target Stop / Platform") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(stopExpanded) },
                    modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth(),
                )
                ExposedDropdownMenu(expanded = stopExpanded, onDismissRequest = { stopExpanded = false }) {
                    routeStops.forEach { s ->
                        DropdownMenuItem(
                            text = { Text("${s.name} (${s.stopId})") },
                            onClick = { selectedStopId = s.stopId; stopExpanded = false },
                        )
                    }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(selected = selectedDirection == 1, onClick = { selectedDirection = 1 }, label = { Text("Up") })
                FilterChip(selected = selectedDirection == -1, onClick = { selectedDirection = -1 }, label = { Text("Down") })
                Spacer(Modifier.width(8.dp))
                FilterChip(selected = selectedStopMode == "AUTO", onClick = { selectedStopMode = "AUTO" }, label = { Text("AUTO") })
                FilterChip(selected = selectedStopMode == "MANUAL", onClick = { selectedStopMode = "MANUAL" }, label = { Text("MANUAL") })
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Reset occupancy to 0 when moving", style = MaterialTheme.typography.bodySmall)
                Switch(resetOccupancy, { resetOccupancy = it })
            }
            Button(
                onClick = {
                    val bus = selectedBus ?: return@Button
                    val targetStop = routeStops.firstOrNull { it.stopId == selectedStopId }?.stopId
                        ?: routeStops.firstOrNull()?.stopId ?: return@Button
                    busy = true
                    scope.launch {
                        runCatching {
                            api.adminSetBusPosition(
                                token,
                                bus.vehicleId,
                                AdminBusPositionRequest(
                                    stop_id = targetStop,
                                    direction = selectedDirection,
                                    stop_mode = selectedStopMode,
                                    reset_occupancy = resetOccupancy,
                                ),
                            )
                            refreshOverview()
                        }.onSuccess {
                            status = "Moved ${bus.vehicleId} to $targetStop ($selectedStopMode)."
                        }.onFailure { handleFailure(it) }
                        busy = false
                    }
                },
                enabled = !busy && selectedBus != null,
                modifier = Modifier.fillMaxWidth().height(46.dp),
                shape = RoundedCornerShape(12.dp),
            ) { Text("Apply Bus Position", fontWeight = FontWeight.SemiBold) }
        }

        TransitCard {
            Text("Adjust Bus Occupancy", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = occupancyInput,
                    onValueChange = { occupancyInput = it.filter(Char::isDigit).take(3) },
                    label = { Text("Passengers") },
                    singleLine = true,
                    modifier = Modifier.weight(1f),
                )
                Button(
                    onClick = {
                        val bus = selectedBus ?: return@Button
                        val count = occupancyInput.toIntOrNull() ?: 0
                        busy = true
                        scope.launch {
                            runCatching {
                                api.adminSetBusOccupancy(token, bus.vehicleId, AdminBusOccupancyRequest(count))
                                refreshOverview()
                            }.onSuccess {
                                status = "Updated ${bus.vehicleId} occupancy to $count."
                            }.onFailure { handleFailure(it) }
                            busy = false
                        }
                    },
                    enabled = !busy && selectedBus != null,
                    shape = RoundedCornerShape(10.dp),
                ) { Text("Set") }
                OutlinedButton(
                    onClick = {
                        val bus = selectedBus ?: return@OutlinedButton
                        occupancyInput = "0"
                        busy = true
                        scope.launch {
                            runCatching {
                                api.adminSetBusOccupancy(token, bus.vehicleId, AdminBusOccupancyRequest(0))
                                refreshOverview()
                            }.onSuccess {
                                status = "Cleared occupancy on ${bus.vehicleId}."
                            }.onFailure { handleFailure(it) }
                            busy = false
                        }
                    },
                    enabled = !busy && selectedBus != null,
                    shape = RoundedCornerShape(10.dp),
                ) { Text("Zero") }
            }
        }

        Text(status, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }

    if (confirmReset) {
        AlertDialog(
            onDismissRequest = { confirmReset = false },
            title = { Text("Reset Emulator & Fleet?") },
            text = { Text("This clears all active tickets, occupancy counts, alerts, and resets every bus back to its starting stop.") },
            confirmButton = {
                Button(
                    onClick = {
                        confirmReset = false
                        busy = true
                        scope.launch {
                            runCatching { api.adminReset(token, AdminResetRequest(reseed_demo = true)) }
                                .onSuccess { data ->
                                    overview = data
                                    status = "Emulator reset • ${data.activeBuses} buses reseeded."
                                }.onFailure { handleFailure(it) }
                            busy = false
                        }
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = TransitColors.CrowdFull),
                ) { Text("Reset") }
            },
            dismissButton = { TextButton(onClick = { confirmReset = false }) { Text("Cancel") } },
        )
    }
}

@Composable
private fun StatTile(label: String, value: String, modifier: Modifier = Modifier) {
    Surface(color = MaterialTheme.colorScheme.surfaceVariant, shape = RoundedCornerShape(12.dp), modifier = modifier) {
        Column(Modifier.padding(10.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(value, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = TransitColors.TealPrimary)
            Text(label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}
