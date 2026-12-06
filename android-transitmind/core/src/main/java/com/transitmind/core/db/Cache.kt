package com.transitmind.core.db

import androidx.room.*

@Entity(tableName = "bus_cache")
data class CachedBus(@PrimaryKey val id: String, val json: String, val savedAt: Long)
@Entity(tableName = "stop_cache")
data class CachedStop(@PrimaryKey val id: String, val json: String, val savedAt: Long)
@Dao interface CacheDao {
    @Query("SELECT * FROM bus_cache ORDER BY savedAt DESC") suspend fun buses(): List<CachedBus>
    @Insert(onConflict = OnConflictStrategy.REPLACE) suspend fun saveBus(bus: CachedBus)
    @Query("SELECT * FROM stop_cache ORDER BY savedAt DESC") suspend fun stops(): List<CachedStop>
    @Insert(onConflict = OnConflictStrategy.REPLACE) suspend fun saveStop(stop: CachedStop)
}
@Database(entities=[CachedBus::class,CachedStop::class], version=1, exportSchema=false)
abstract class TransitDatabase: RoomDatabase(){ abstract fun cacheDao(): CacheDao }
