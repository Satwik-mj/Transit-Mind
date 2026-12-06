package com.transitmind.core.network

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.net.wifi.WifiManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import java.net.Inet4Address
import java.util.concurrent.atomic.AtomicBoolean

sealed interface MdnsStatus {
    data object Idle : MdnsStatus
    data object Searching : MdnsStatus
    data class Discovered(
        val url: String,
        val serviceName: String,
        val host: String,
        val port: Int,
    ) : MdnsStatus
    data class Failed(val reason: String) : MdnsStatus
}

class BackendEndpointStore(
    context: Context,
    private val fallbackUrl: String,
) {
    private val prefs = context.applicationContext.getSharedPreferences("transitmind_network", Context.MODE_PRIVATE)
    private val normalizedFallback = normalizeUrl(fallbackUrl) ?: "http://10.0.2.2:8000"

    private val _manualUrl = MutableStateFlow(normalizeUrl(prefs.getString(KEY_MANUAL_URL, null)))
    val manualUrl: StateFlow<String?> = _manualUrl.asStateFlow()

    private val _mdnsStatus = MutableStateFlow<MdnsStatus>(MdnsStatus.Idle)
    val mdnsStatus: StateFlow<MdnsStatus> = _mdnsStatus.asStateFlow()

    private val _activeBaseUrl = MutableStateFlow(resolveActiveUrl())
    val activeBaseUrl: StateFlow<String> = _activeBaseUrl.asStateFlow()

    fun currentHttpUrl(): HttpUrl {
        val raw = _activeBaseUrl.value
        return raw.toHttpUrlOrNull() ?: normalizedFallback.toHttpUrlOrNull()!!
    }

    fun onMdnsStatus(status: MdnsStatus) {
        _mdnsStatus.value = status
        if (status is MdnsStatus.Discovered) {
            prefs.edit().putString(KEY_LAST_MDNS_URL, status.url).apply()
            _activeBaseUrl.value = resolveActiveUrl()
        }
    }

    fun setManualUrl(url: String?) {
        val normalized = normalizeUrl(url)
        prefs.edit().apply {
            if (normalized == null) remove(KEY_MANUAL_URL) else putString(KEY_MANUAL_URL, normalized)
        }.apply()
        _manualUrl.value = normalized
        _activeBaseUrl.value = resolveActiveUrl()
    }

    private fun resolveActiveUrl(): String {
        _manualUrl.value?.let { return it }
        val current = _mdnsStatus.value
        if (current is MdnsStatus.Discovered) return current.url
        normalizeUrl(prefs.getString(KEY_LAST_MDNS_URL, null))?.let { return it }
        return normalizedFallback
    }

    companion object {
        private const val KEY_MANUAL_URL = "manual_base_url"
        private const val KEY_LAST_MDNS_URL = "last_mdns_base_url"

        fun normalizeUrl(raw: String?): String? {
            val trimmed = raw?.trim().orEmpty()
            if (trimmed.isEmpty()) return null
            val withScheme = if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
                trimmed
            } else {
                "http://$trimmed"
            }
            return withScheme.trimEnd('/').takeIf { it.toHttpUrlOrNull() != null }
        }
    }
}

class MdnsDiscoveryManager(
    context: Context,
    private val endpointStore: BackendEndpointStore,
    private val serviceType: String = "_transitmind._tcp.",
) {
    private val appContext = context.applicationContext
    private val nsdManager = appContext.getSystemService(Context.NSD_SERVICE) as? NsdManager
    private val wifiManager = appContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager
    private var multicastLock: WifiManager.MulticastLock? = null
    private var discoveryListener: NsdManager.DiscoveryListener? = null
    private val resolving = AtomicBoolean(false)

    @Synchronized
    fun start() {
        val manager = nsdManager ?: run {
            endpointStore.onMdnsStatus(MdnsStatus.Failed("NSD service unavailable"))
            return
        }
        if (discoveryListener != null) return

        acquireMulticastLock()
        endpointStore.onMdnsStatus(MdnsStatus.Searching)

        val listener = object : NsdManager.DiscoveryListener {
            override fun onDiscoveryStarted(regType: String) {
                endpointStore.onMdnsStatus(MdnsStatus.Searching)
            }

            override fun onServiceFound(serviceInfo: NsdServiceInfo) {
                if (!serviceInfo.serviceType.contains("_transitmind._tcp")) return
                if (!resolving.compareAndSet(false, true)) return
                resolveService(manager, serviceInfo)
            }

            override fun onServiceLost(serviceInfo: NsdServiceInfo) = Unit

            override fun onDiscoveryStopped(serviceType: String) = Unit

            override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) {
                endpointStore.onMdnsStatus(MdnsStatus.Failed("Discovery start failed ($errorCode)"))
                stop()
            }

            override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) {
                releaseMulticastLock()
            }
        }

        discoveryListener = listener
        runCatching {
            manager.discoverServices(serviceType, NsdManager.PROTOCOL_DNS_SD, listener)
        }.onFailure { err ->
            discoveryListener = null
            releaseMulticastLock()
            endpointStore.onMdnsStatus(MdnsStatus.Failed(err.message ?: "mDNS discovery error"))
        }
    }

    @Synchronized
    fun stop() {
        val listener = discoveryListener
        discoveryListener = null
        resolving.set(false)
        if (listener != null) {
            runCatching { nsdManager?.stopServiceDiscovery(listener) }
        }
        releaseMulticastLock()
    }

    fun restart() {
        stop()
        start()
    }

    @Suppress("DEPRECATION")
    private fun resolveService(manager: NsdManager, serviceInfo: NsdServiceInfo) {
        runCatching {
            manager.resolveService(serviceInfo, object : NsdManager.ResolveListener {
                override fun onResolveFailed(info: NsdServiceInfo, errorCode: Int) {
                    resolving.set(false)
                }

                override fun onServiceResolved(resolved: NsdServiceInfo) {
                    resolving.set(false)
                    val hostAddr = resolved.host
                    val txtIp = resolved.attributes["ip"]?.decodeToString()?.trim()?.takeIf { it.isNotBlank() }
                    val host = when {
                        txtIp != null -> txtIp
                        hostAddr is Inet4Address && !hostAddr.hostAddress.isNullOrBlank() -> hostAddr.hostAddress!!
                        else -> hostAddr?.hostAddress?.substringBefore('%') ?: return
                    }
                    val formattedHost = if (host.contains(":")) "[$host]" else host
                    val port = resolved.port.takeIf { it > 0 } ?: 8000
                    val url = "http://$formattedHost:$port"
                    endpointStore.onMdnsStatus(
                        MdnsStatus.Discovered(
                            url = url,
                            serviceName = resolved.serviceName,
                            host = host,
                            port = port,
                        )
                    )
                }
            })
        }.onFailure {
            resolving.set(false)
        }
    }

    private fun acquireMulticastLock() {
        if (multicastLock?.isHeld == true) return
        runCatching {
            multicastLock = wifiManager?.createMulticastLock("transitmind-mdns")?.apply {
                setReferenceCounted(false)
                acquire()
            }
        }
    }

    private fun releaseMulticastLock() {
        runCatching {
            if (multicastLock?.isHeld == true) {
                multicastLock?.release()
            }
        }
        multicastLock = null
    }
}
