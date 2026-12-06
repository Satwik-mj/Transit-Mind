package com.transitmind.core.di

import android.content.Context
import androidx.room.Room
import com.transitmind.core.db.TransitDatabase
import com.transitmind.core.network.BackendEndpointStore
import com.transitmind.core.network.TransitMindApi
import com.transitmind.core.repository.*
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import okhttp3.OkHttpClient
import okhttp3.Interceptor

object CoreFactory {
    fun api(baseUrl: String, apiKey: String = "", endpointStore: BackendEndpointStore? = null): TransitMindApi {
        val client = OkHttpClient.Builder()
            .addInterceptor(Interceptor { chain ->
                val original = chain.request()
                val targetUrl = endpointStore?.currentHttpUrl()?.let { target ->
                    original.url.newBuilder()
                        .scheme(target.scheme)
                        .host(target.host)
                        .port(target.port)
                        .build()
                } ?: original.url
                val request = original.newBuilder().url(targetUrl).apply {
                    if (apiKey.isNotBlank()) addHeader("X-API-Key", apiKey)
                }.build()
                chain.proceed(request)
            })
            .build()
        return Retrofit.Builder().baseUrl(if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/")
            .client(client).addConverterFactory(GsonConverterFactory.create()).build().create(TransitMindApi::class.java)
    }
    fun db(context: Context) = Room.databaseBuilder(context, TransitDatabase::class.java, "transitmind-cache.db").build()
    fun repository(
        context: Context,
        fake: Boolean,
        baseUrl: String,
        apiKey: String = "",
        endpointStore: BackendEndpointStore? = null,
    ): TransitRepository = if (fake) FakeTransitRepository() else ApiTransitRepository(api(baseUrl, apiKey, endpointStore))
}
