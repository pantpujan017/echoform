package org.echoform.mobile

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.view.View
import android.view.WindowInsets
import android.widget.*

class Setup : Activity() {
    private lateinit var body: LinearLayout
    private lateinit var result: TextView
    private lateinit var ask: Button
    private lateinit var window: Button
    private lateinit var question: EditText
    private var page = 0
    private val instructions = "Switch to the app you want help with. Focus a control with TalkBack, then use the Echoform accessibility shortcut."
    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()
    private fun column() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
    private fun label(value: String, size: Float) = TextView(this).apply {
        text = value
        textSize = size
        setPadding(0, dp(8), 0, dp(8))
    }
    private fun button(title: String, action: () -> Unit) = Button(this).apply {
        text = title
        isAllCaps = false
        minHeight = dp(48)
        setOnClickListener { action() }
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val root = column()
        root.setOnApplyWindowInsetsListener { view, insets ->
            val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
            view.setPadding(dp(16) + bars.left, bars.top, dp(16) + bars.right, bars.bottom)
            insets
        }
        val scroll = ScrollView(this)
        val panel = column()
        root.addView(scroll)
        scroll.addView(panel)
        panel.addView(label("Echoform", 28f).apply { isAccessibilityHeading = true })
        panel.addView(button("Accessibility settings") { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) })
        val tabs = LinearLayout(this)
        ask = button("Ask") { select(0) }
        window = button("Window") { select(1) }
        for (tab in listOf(ask, window)) tabs.addView(tab, LinearLayout.LayoutParams(0, -2, 1f))
        panel.addView(tabs)
        body = column()
        panel.addView(body)
        question = EditText(this).apply {
            hint = "Message about a focused control"
            setSingleLine()
            setText(state?.getString("draft") ?: Workspace.pending)
        }
        setContentView(root)
        select(state?.getInt("page") ?: 0)
    }

    private fun select(index: Int) {
        page = index
        ask.isSelected = index == 0
        window.isSelected = index == 1
        ask.stateDescription = if (ask.isSelected) "Selected" else null
        window.stateDescription = if (window.isSelected) "Selected" else null
        body.removeAllViews()
        result = label("", 18f).apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
        body.addView(result)
        if (page == 0) {
            body.addView(question)
            body.addView(button("Ask about a control") {
                val message = question.text.toString().trim()
                if (message.isEmpty()) question.error = "Enter a question first."
                else {
                    Workspace.status = ""
                    Workspace.pending = message
                    refresh()
                }
            })
        }
        refresh()
    }

    private fun refresh() {
        val last = Workspace.latest
        val content = when {
            page == 1 && last != null -> "Focused control\n${last.source}\n${last.answer}"
            page == 1 -> "No control captured. $instructions"
            Workspace.pending.isNotEmpty() -> "Question ready: ${Workspace.pending}\n$instructions"
            last != null -> "${last.question.ifEmpty { "Describe control" }}\n\n${last.answer}"
            else -> instructions
        }
        result.text = listOf(Workspace.status, content).filter { it.isNotBlank() }.joinToString("\n\n")
    }

    override fun onResume() {
        super.onResume()
        Workspace.observer = ::refresh
        refresh()
    }

    override fun onPause() {
        Workspace.observer = null
        super.onPause()
    }

    override fun onSaveInstanceState(state: Bundle) {
        super.onSaveInstanceState(state)
        state.putInt("page", page)
        state.putString("draft", question.text.toString())
    }
}
