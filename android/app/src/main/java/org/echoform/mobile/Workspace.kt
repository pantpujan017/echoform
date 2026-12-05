package org.echoform.mobile

/** Only the pending question and latest result live in the app process. */
internal object Workspace {
    data class Result(val question: String, val answer: String, val source: String)
    var pending = ""
    var status = ""
    var latest: Result? = null
    var observer: (() -> Unit)? = null

    fun finish(question: String, answer: String, source: String) {
        if (pending == question) pending = ""
        status = ""
        latest = Result(question, answer, source)
        observer?.invoke()
    }
}
