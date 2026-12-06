package com.transitmind.core.live

import com.transitmind.core.network.BackendEndpointStore
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.sse.EventSource
import okhttp3.sse.EventSourceListener
import okhttp3.sse.EventSources
import kotlinx.coroutines.DelicateCoroutinesApi
import kotlinx.coroutines.GlobalScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

class LiveStreamClient(
    private val baseUrl: String,
    private val client: OkHttpClient = OkHttpClient(),
    private val endpointStore: BackendEndpointStore? = null,
) {
    private val _messages = MutableStateFlow<String?>(null)
    val messages: StateFlow<String?> = _messages
    private var source: EventSource? = null

    fun connect() {
        source?.cancel()
        val resolvedBase = endpointStore?.activeBaseUrl?.value ?: baseUrl
        val request = Request.Builder()
            .url(resolvedBase.trimEnd('/') + "/v1/stream")
            .header("Accept", "text/event-stream")
            .build()
        val factory = EventSources.createFactory(client)
        source = factory.newEventSource(request, object : EventSourceListener() {
            override fun onEvent(eventSource: EventSource, id: String?, type: String?, data: String) {
                _messages.value = data
            }

            @OptIn(DelicateCoroutinesApi::class)
            override fun onFailure(eventSource: EventSource, t: Throwable?, response: okhttp3.Response?) {
                GlobalScope.launch {
                    delay(3000)
                    connect()
                }
            }
        })
    }

    fun close() {
        source?.cancel()
        source = null
    }
}
