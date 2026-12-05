$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
try {
    Add-Type -AssemblyName System.Speech
    $available = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
    if (!$available.Count) { throw 'Install a Windows speech recognition language and try again.' }
    $selected = $available | Where-Object {$_.Culture.Name -eq (Get-Culture).Name} | Select-Object -First 1
    if (!$selected) { $selected = $available[0] }
    $engine = [System.Speech.Recognition.SpeechRecognitionEngine]::new($selected)
    $engine.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
    try { $engine.SetInputToDefaultAudioDevice() }
    catch { throw 'Microphone unavailable. Check your input device and Windows microphone access.' }
    try { [Console]::Beep(880,120) } catch {}
    $heard = $engine.Recognize([TimeSpan]::FromSeconds(8))
    if (!$heard -or !$heard.Text) { throw 'No question heard. Try again after the tone.' }
    @{text=$heard.Text} | ConvertTo-Json -Compress
} catch {
    @{error=$_.Exception.Message} | ConvertTo-Json -Compress
} finally {
    if ($engine) { $engine.Dispose() }
}