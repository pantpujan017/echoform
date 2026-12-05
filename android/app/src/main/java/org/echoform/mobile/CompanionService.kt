package org.echoform.mobile

import android.accessibilityservice.AccessibilityButtonController
import android.accessibilityservice.AccessibilityService
import android.graphics.Bitmap
import android.graphics.Rect
import android.speech.tts.TextToSpeech
import android.view.Display
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import com.google.ai.edge.litertlm.*
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.concurrent.Executors

class CompanionService : AccessibilityService() {
    private val worker = Executors.newSingleThreadExecutor()
    private var engine: Engine? = null
    private var speech: TextToSpeech? = null
    private var generation = 0
    private var busy = false
    private fun say(message: String) { speech?.speak(message, TextToSpeech.QUEUE_FLUSH, null, "description") }
    override fun onServiceConnected() {
        speech = TextToSpeech(this) {}
        accessibilityButtonController.registerAccessibilityButtonCallback(object : AccessibilityButtonController.AccessibilityButtonCallback() {
            override fun onClicked(controller: AccessibilityButtonController) { describe() }
        })
    }
    override fun onAccessibilityEvent(event: AccessibilityEvent?) { generation++ }
    override fun onInterrupt() { generation++; speech?.stop() }

    private fun describe() {
        val node = findFocus(AccessibilityNodeInfo.FOCUS_ACCESSIBILITY)
        if (node == null) { say("Focus a control first."); return }
        if (node.isPassword || node.isEditable) { say("Text field."); return }
        val name = node.contentDescription?.toString()?.takeIf { it.isNotBlank() } ?: node.text?.toString()
        if (!name.isNullOrBlank()) { say(name); return }
        if (busy) { say("Still checking the previous control."); return }
        val model = File(getExternalFilesDir(null), "gemma.litertlm")
        if (!model.isFile) { say("Install the Gemma model to identify this control."); return }
        val bounds = Rect().also { node.getBoundsInScreen(it) }
        val ticket = generation
        busy = true
        takeScreenshot(Display.DEFAULT_DISPLAY, mainExecutor, object : TakeScreenshotCallback {
            override fun onFailure(code: Int) { busy = false; say("Cannot capture this screen.") }
            override fun onSuccess(result: ScreenshotResult) {
                result.hardwareBuffer.use { buffer ->
                    if (generation != ticket) { busy = false; return }
                    val frame = Bitmap.wrapHardwareBuffer(buffer, result.colorSpace)
                    if (frame == null || !bounds.intersect(0,0,frame.width,frame.height)) {
                        frame?.recycle(); busy = false; say("Cannot locate this control."); return
                    }
                    val region = Bitmap.createBitmap(frame,bounds.left,bounds.top,bounds.width(),bounds.height())
                    val crop = region.copy(Bitmap.Config.ARGB_8888,false)
                    region.recycle()
                    if (frame !== region) frame.recycle()
                    worker.execute {
                        val answer = try {
                            val runtime = engine ?: Engine(EngineConfig(modelPath=model.absolutePath, backend=Backend.CPU(), visionBackend=Backend.GPU())).also { it.initialize(); engine=it }
                            val bytes = ByteArrayOutputStream().use { crop.compress(Bitmap.CompressFormat.PNG,100,it); it.toByteArray() }
                            runtime.createConversation().use { chat ->
                                val reply = chat.sendMessage(Contents.of(Content.ImageBytes(bytes), Content.Text("Suggest a short accessible name for this control. If ambiguous return unknown. Reply only with the name."))).toString().trim()
                                if (reply.isBlank() || reply.length > 80 || reply.equals("unknown",true)) "Unknown control." else "Suggested label: " + reply
                            }
                        } catch (e: Exception) { "Visual description unavailable." }
                        finally { crop.recycle() }
                        mainExecutor.execute { busy=false; if (generation == ticket) say(answer) }
                    }
                }
            }
        })
    }
    override fun onDestroy() {
        generation++
        speech?.shutdown()
        worker.execute { engine?.close() }
        worker.shutdown()
        super.onDestroy()
    }
}