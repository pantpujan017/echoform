# Echoform Android prototype

Open this directory in Android Studio with Android SDK 35, Gradle 8.10.2 and a Java 21 Gradle runtime. Build the debug app for an ARM64 Android 11+ phone. Model inference requires a compatible GPU for the vision encoder.

Download the Gemma 4 E2B instruction-tuned multimodal .litertlm file from https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm and keep the filename for the command below. With USB debugging enabled, install the app, launch it, and provision the model:

    adb shell mkdir -p /sdcard/Android/data/org.echoform.mobile/files
    adb push YOUR_MODEL.litertlm /sdcard/Android/data/org.echoform.mobile/files/gemma.litertlm

Turn on TalkBack. In Accessibility settings enable Echoform and assign its accessibility button shortcut. In another app, focus a labeled control and trigger Echoform, then repeat on an unlabeled icon. Listen for a suggestion. Move focus during inference and check that a stale suggestion is discarded. Try a protected screen and an editable field. No screen image is saved by this service.

This first slice uses the focused control crop only. Screen summaries, nearby context, label memory and a GUI-Owl comparison are pending.
