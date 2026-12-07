package com.transitmind.app

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.lifecycle.lifecycleScope
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.navigation.compose.*
import com.transitmind.core.di.CoreFactory
import com.transitmind.core.model.Bus
import com.transitmind.core.model.Stop
import com.transitmind.core.model.formatArrivalClock
import com.transitmind.core.model.stopLabel
import com.transitmind.core.network.BackendEndpointStore
import com.transitmind.core.network.MdnsDiscoveryManager
import com.transitmind.core.network.MdnsStatus
import com.transitmind.core.repository.TransitRepository
import com.transitmind.core.ui.*
import com.transitmind.feature.alerts.AlertsScreen
import com.transitmind.feature.journey.JourneyScreen
import com.transitmind.feature.map.MapScreen
import com.transitmind.feature.settings.SettingsScreen
import com.transitmind.feature.stop.StopScreen
import com.transitmind.core.alerts.AlertPreferences
import com.google.firebase.messaging.FirebaseMessaging

class MainActivity: ComponentActivity() {
    private val locationPermission = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { }
    private var mdnsDiscovery: MdnsDiscoveryManager? = null
    private lateinit var endpointStore: BackendEndpointStore

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val permissions = mutableListOf(Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_FINE_LOCATION)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            permissions.add(Manifest.permission.POST_NOTIFICATIONS)
        }
        locationPermission.launch(permissions.toTypedArray())
        endpointStore = BackendEndpointStore(this, BuildConfig.API_BASE_URL)
        if (!BuildConfig.FAKE_DATA) {
            mdnsDiscovery = MdnsDiscoveryManager(this, endpointStore)
        }
        val base = CoreFactory.repository(this, BuildConfig.FAKE_DATA, BuildConfig.API_BASE_URL, BuildConfig.API_KEY, endpointStore)
        val repo = if (BuildConfig.FAKE_DATA) base else com.transitmind.core.repository.CachedTransitRepository(base, CoreFactory.db(this).cacheDao())
        val prefs = AlertPreferences(this)
        if (!BuildConfig.FAKE_DATA) {
            // Push notifications are optional for the course demo. The app must still
            // work when Firebase has not yet been configured for this package.
            runCatching {
                FirebaseMessaging.getInstance().token.addOnSuccessListener { token ->
                    getSharedPreferences("transitmind", MODE_PRIVATE).edit().putString("fcmToken", token).apply()
                    lifecycleScope.launch { repo.registerDevice(android.os.Build.MODEL + "-" + android.provider.Settings.Secure.getString(contentResolver, android.provider.Settings.Secure.ANDROID_ID), token) }
                }
            }
        }
        val api = CoreFactory.api(BuildConfig.API_BASE_URL, BuildConfig.API_KEY, endpointStore)
        setContent {
            TransitMindTheme {
                TransitMindApp(repo, prefs, api, if (BuildConfig.FAKE_DATA) null else endpointStore) { mdnsDiscovery?.restart() }
            }
        }
    }

    override fun onStart() {
        super.onStart()
        mdnsDiscovery?.start()
    }

    override fun onStop() {
        mdnsDiscovery?.stop()
        super.onStop()
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TransitMindApp(
    repo: TransitRepository,
    prefs: AlertPreferences,
    api: com.transitmind.core.network.TransitMindApi,
    endpointStore: BackendEndpointStore?,
    onRescanMdns: () -> Unit,
) {
    val nav=rememberNavController(); var selectedBus by remember { mutableStateOf<Bus?>(null) }
    // Stop list loaded once; Journey and the bus dialog use it to show "Name (CODE)".
    var stops by remember { mutableStateOf<List<Stop>>(emptyList()) }
    val mdnsStatus by (endpointStore?.mdnsStatus?.collectAsState() ?: remember { mutableStateOf<MdnsStatus>(MdnsStatus.Idle) })
    LaunchedEffect(Unit) {
        while (stops.isEmpty()) {
            runCatching { repo.nearby(22.54,88.35) }.onSuccess { list -> stops = list.sortedBy { it.id } }
            if (stops.isEmpty()) delay(3_000)
        }
    }
    val stopNames = remember(stops) { stops.associate { it.id to it.name } }
    val navItems = listOf(
        Triple("map", "Map", Icons.Rounded.Place),
        Triple("stop", "Stops", Icons.Rounded.DirectionsBus),
        Triple("journey", "Journey", Icons.Rounded.Route),
        Triple("admin", "Admin", Icons.Rounded.AdminPanelSettings),
        Triple("alerts", "Alerts", Icons.Rounded.Notifications),
        Triple("settings", "Settings", Icons.Rounded.Settings),
    )
    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Icon(Icons.Rounded.DirectionsBus, contentDescription = null, tint = TransitColors.TealPrimary)
                        Text("TransitMind", fontWeight = FontWeight.Bold)
                    }
                },
                actions = {
                    if (endpointStore != null) {
                        val (dotColor, label) = when (mdnsStatus) {
                            is MdnsStatus.Discovered -> TransitColors.CrowdLow to "LAN"
                            MdnsStatus.Searching -> TransitColors.CrowdMedium to "Scanning"
                            is MdnsStatus.Failed -> TransitColors.CrowdFull to "Offline"
                            MdnsStatus.Idle -> TransitColors.MutedText to "Local"
                        }
                        Surface(
                            color = MaterialTheme.colorScheme.surfaceVariant,
                            shape = RoundedCornerShape(16.dp),
                            modifier = Modifier.padding(end = 12.dp),
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                            ) {
                                Box(Modifier.size(7.dp).clip(CircleShape).background(dotColor))
                                Text(label, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = TransitColors.CardBg),
            )
        },
        bottomBar = {
            val currentRoute = nav.currentBackStackEntryAsState().value?.destination?.route
            NavigationBar(containerColor = TransitColors.CardBg, tonalElevation = 4.dp) {
                navItems.forEach { (route, label, icon) ->
                    NavigationBarItem(
                        selected = currentRoute == route,
                        onClick = {
                            if (currentRoute != route) {
                                nav.navigate(route) {
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            }
                        },
                        icon = { Icon(icon, contentDescription = label) },
                        label = { Text(label, maxLines = 1) },
                    )
                }
            }
        },
    ) { padding ->
        NavHost(nav,startDestination="map",modifier=Modifier.padding(padding)) {
            composable("map") { MapHome(repo,onBus={selectedBus=it}) }
            composable("stop") { StopHome(repo,onBus={selectedBus=it}) }
            composable("journey") { JourneyScreen(repo,stops){selectedBus=it} }
            composable("admin") { AdminScreen(api, endpointStore) }
            composable("alerts") { AlertsScreen(repo, prefs) }
            composable("settings") { SettingsScreen(endpointStore, onRescanMdns) }
        }
    }
    selectedBus?.let { b -> BusDetailDialog(repo,b,stopNames,onDismiss={selectedBus=null}) }
}

@Composable private fun MapHome(repo:TransitRepository,onBus:(Bus)->Unit) {
    var stops by remember { mutableStateOf<List<Stop>>(emptyList()) }; var buses by remember { mutableStateOf<List<Bus>>(emptyList()) }
    LaunchedEffect(Unit) {
        while (true) {
            runCatching { stops=repo.nearby(22.54,88.35); buses=listOf("R1", "R2", "R3").flatMap { routeId -> repo.buses(routeId) }.distinctBy { it.id } }
            delay(5_000)
        }
    }
    MapScreen(stops,buses,null,onBus)
}
@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun StopHome(repo:TransitRepository,onBus:(Bus)->Unit) {
    var stops by remember { mutableStateOf<List<Stop>>(emptyList()) }
    var selected by remember { mutableStateOf<Stop?>(null) }
    var expanded by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        runCatching { repo.nearby(22.54,88.35) }.onSuccess { list ->
            stops = list
            if (selected == null) selected = list.firstOrNull()
        }
    }
    Column(Modifier.fillMaxSize()) {
        ExposedDropdownMenuBox(expanded=expanded,onExpandedChange={expanded=it},modifier=Modifier.fillMaxWidth().padding(horizontal=16.dp, vertical=8.dp)) {
            OutlinedTextField(value=selected?.let { "${it.name} (${it.id})" } ?: "Loading stops…",onValueChange={},readOnly=true,label={Text("Select bus stop")},trailingIcon={ExposedDropdownMenuDefaults.TrailingIcon(expanded)},modifier=Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth())
            ExposedDropdownMenu(expanded=expanded,onDismissRequest={expanded=false}) {
                stops.forEach { item -> DropdownMenuItem(text={Text("${item.name} (${item.id})")},onClick={selected=item;expanded=false}) }
            }
        }
        selected?.let { StopScreen(repo,it,onBus) } ?: Text("Loading available stops…",Modifier.padding(16.dp))
    }
}
@Composable private fun BusDetailDialog(repo:TransitRepository,bus:Bus,names:Map<String,String>,onDismiss:()->Unit) {
    var liveBus by remember(bus.id) { mutableStateOf(bus) }
    var predictions by remember { mutableStateOf(emptyList<com.transitmind.core.model.Prediction>()) }
    LaunchedEffect(bus.id) {
        while (true) {
            runCatching {
                liveBus = repo.bus(bus.id)
                predictions = repo.forecast(bus.id, liveBus.currentStop)
            }
            delay(5_000)
        }
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text(liveBus.id, fontWeight = FontWeight.Bold)
                CrowdBadge(liveBus.crowdLevel, liveBus.crowdLabel)
            }
        },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("At ${stopLabel(liveBus.currentStop, names)}", fontWeight = FontWeight.SemiBold)
                OccupancyBar(liveBus.occupancy, liveBus.capacity, liveBus.crowdLevel)
                Text("Now: ${liveBus.occupancy}/${liveBus.capacity} (${liveBus.crowdPct.toInt()}% full)")
                Text("ETA: ${liveBus.etaMin.toInt()} min (${formatArrivalClock(liveBus.estimatedArrivalAt, liveBus.etaMin)}) • Confidence ${(liveBus.confidence * 100).toInt()}% (${liveBus.freshness})", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (predictions.isNotEmpty()) {
                    HorizontalDivider(color = TransitColors.CardBorder)
                    Text("Forecast at upcoming stops", style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
                    predictions.forEach {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("+${it.stopsAhead} ${stopLabel(it.forStop, names)}", style = MaterialTheme.typography.bodySmall)
                            Text("${it.crowdPct.toInt()}% • ${it.crowdLevel}", style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("Close") } },
    )
}
