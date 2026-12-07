package iqonli.vers

import com.google.gson.JsonElement
import com.google.gson.JsonObject

/** Kotlin convenience wrapper around the shared Java implementation. */
class VersKotlinClient(
    sources: List<String>? = null,
    timeoutMillis: Int = 5000
) {
    private val delegate = VersClient(sources, timeoutMillis)
    @Throws(Exception::class)
    fun getRawApp(app: String): String = delegate.getRawApp(app)

    @Throws(Exception::class)
    fun getApp(app: String): JsonObject = delegate.getApp(app)

    @Throws(Exception::class)
    fun getField(app: String, field: String): JsonElement = delegate.getField(app, field)

    @Throws(Exception::class)
    fun getFieldText(app: String, field: String): String = delegate.getFieldText(app, field)

    @Throws(Exception::class)
    fun getRawAll(): String = delegate.getRawAll()

    @Throws(Exception::class)
    fun getAll(): JsonObject = delegate.getAll()

    fun check(localJson: String): VersClient.Result = delegate.check(localJson)
}
