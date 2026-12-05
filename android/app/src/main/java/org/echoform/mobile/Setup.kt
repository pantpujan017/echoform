package org.echoform.mobile

import android.app.Activity
import android.os.Bundle
import android.content.Intent
import android.provider.Settings
import android.widget.*

class Setup : Activity() {
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val panel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(24,64,24,24) }
        panel.addView(TextView(this).apply { text = "Echoform companion\nEnable Echoform, assign its accessibility button shortcut, then use the shortcut while TalkBack focuses a control. On unlabeled controls, a cropped image is processed on this device. Model setup is required for visual suggestions." })
        panel.addView(Button(this).apply { text = "Accessibility settings"; setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) } })
        setContentView(panel)
    }
}