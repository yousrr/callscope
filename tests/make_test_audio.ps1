# These are synthetic voices. No microphone is used.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force -Path 'test-results\audio' | Out-Null
Add-Type -AssemblyName System.Speech
$lines = @(
    'Hello. I am calling because my last invoice contains an extra charge. Could you please check my account?',
    'Of course. I can check the invoice. Please tell me the date of the charge and the amount.',
    'The charge was added on Monday. It is twenty five dollars. I did not order this service.',
    'Thank you. I found the duplicate charge. I will remove it and send you a corrected invoice today.'
)
for ($index=0; $index -lt $lines.Length; $index++) {
    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $voiceName = if ($index % 2 -eq 0) { 'Microsoft David Desktop' } else { 'Microsoft Zira Desktop' }
    $synth.SelectVoice($voiceName)
    $outputPath = Join-Path $PWD ('test-results\audio\voice-' + $index + '.wav')
    $synth.SetOutputToWaveFile($outputPath)
    $synth.Speak($lines[$index])
    $synth.Dispose()
}
Write-Output 'Four synthetic speech clips created.'
