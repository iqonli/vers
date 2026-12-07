/*
MIT License

Copyright (c) 2026 IQ Online Studio

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
// by IQ Online Studio, github.com/iqonli/vers

package iqonli.vers

import com.google.gson.JsonElement
import com.google.gson.JsonObject

/** Kotlin convenience wrapper around the shared Java implementation. */
class VersKotlinClient(
    sources: List<String>? = null,
    timeoutMillis: Int = 5000
) {
    private val delegate = VersClient(sources, timeoutMillis)
    fun setSources(sources: List<String>) = delegate.setSources(sources)

    fun addSources(sources: List<String>) = delegate.addSources(sources)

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
