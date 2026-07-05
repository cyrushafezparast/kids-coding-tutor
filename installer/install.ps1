# Pip's Coding Workshop - parent-runnable installer.
# Everything pinned, verified, and written down in install-report.txt.

$ErrorActionPreference = "Stop"

# ---- pins (change only deliberately; see DECISIONS.md in the project) ----
$OllamaVersion = "0.31.1"
# Thonny stays on 4.1.7 deliberately: it bundles Python 3.10, which the
# package shelf's wheels are built for. Thonny 5 bundles Python 3.14, which
# pygame has no wheels for yet. See DECISIONS.md D8 before changing.
$ThonnyVersion = "4.1.7"
$ChatModel     = "qwen3:4b-instruct"
$BackupModel   = "llama3.2:3b"

$Here       = $PSScriptRoot
$Payload    = Join-Path $Here "payload\PipsCodingWorkshop"
$InstallDir = Join-Path $env:LOCALAPPDATA "Programs\PipsCodingWorkshop"
$Report     = Join-Path $Here "install-report.txt"

function Say($text)  { Write-Host $text -ForegroundColor Cyan }
function Note($text) { $text | Out-File $Report -Append -Encoding utf8 }

"Pip's Coding Workshop install report - $(Get-Date)" | Out-File $Report -Encoding utf8

Say @"

 ============================================
   Pip's Coding Workshop - Setup
 ============================================

 Hello! This sets up a coding workshop for your young coder.
 It installs, in order:

   1. Ollama  - runs the tutor's AI brain ON THIS COMPUTER.
                Nothing she types is ever sent to the internet.
   2. Thonny  - a friendly code editor made for beginners.
   3. The AI brain itself (a one-time ~2.5 GB download).
   4. The Workshop app and its safety-checked package shelf.

 It takes 10-20 minutes depending on your internet.
 You don't need to make any technical decisions - if something
 needs your attention, this window will say so in plain English.

 One thing to expect: Windows may show a prompt asking
 "Do you want to allow this app to make changes?" during the
 Thonny step. That's normal - click Yes.

"@

# ---- basic checks --------------------------------------------------------
$ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
Note "RAM: $ram GB"
if ($ram -lt 8) {
    Say " ! This computer has $ram GB of memory. The tutor works best with 8 GB
   or more - it will still run, but the AI may answer quite slowly."
}
$free = [math]::Round((Get-PSDrive C).Free / 1GB)
Note "Free disk: $free GB"
if ($free -lt 12) {
    Say " ! Only $free GB free on C:. Setup needs about 8 GB. Please free some
   space first, then run setup again."
    exit 1
}
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Say " ! This computer is missing 'winget' (Microsoft's app installer).
   It comes free from the Microsoft Store: search for 'App Installer',
   install it, then run this setup again."
    exit 1
}
if (-not (Test-Path $Payload)) {
    Say " ! Can't find the 'payload' folder next to this installer. Make sure
   you copied the WHOLE setup folder from the memory stick, then retry."
    exit 1
}

# ---- 1. Ollama -----------------------------------------------------------
Say " [1/5] Installing Ollama (the AI's engine)..."
winget install --id Ollama.Ollama --version $OllamaVersion --silent `
    --accept-package-agreements --accept-source-agreements | Out-Null
Note "Ollama $OllamaVersion installed via winget (winget verifies download hashes)"
$env:Path = "$env:LOCALAPPDATA\Programs\Ollama;$env:Path"
Say "        done."

# ---- 2. Thonny -----------------------------------------------------------
Say " [2/5] Installing Thonny (the code editor)..."
winget install --id AivarAnnamaa.Thonny --version $ThonnyVersion --silent `
    --accept-package-agreements --accept-source-agreements | Out-Null
Note "Thonny $ThonnyVersion installed via winget"
$ThonnyPython = Join-Path $env:LOCALAPPDATA "Programs\Thonny\python.exe"
if (-not (Test-Path $ThonnyPython)) {
    Say " ! Thonny installed somewhere unexpected. Please tell the person who
   gave you this stick. (Everything else will still work except the
   Package Shop.)"
    Note "WARNING: Thonny python not found at $ThonnyPython"
}
Say "        done."

# ---- 3. The AI brain -----------------------------------------------------
Say " [3/5] Downloading the AI brain (~2.5 GB - the long part, grab a tea)..."
Start-Process "ollama" -ArgumentList "serve" -WindowStyle Hidden -ErrorAction SilentlyContinue
Start-Sleep 5
& ollama pull $ChatModel
& ollama pull $BackupModel
$models = & ollama list
Note "Models installed:`n$models"
Say "        done."

# ---- 4. The Workshop app -------------------------------------------------
Say " [4/5] Installing the Workshop app and its package shelf..."
New-Item -ItemType Directory -Force $InstallDir | Out-Null
Copy-Item "$Payload\*" $InstallDir -Recurse -Force
# Verify every wheel on the shelf against its locked fingerprint.
$shop = Get-Content (Join-Path $InstallDir "_internal\shop.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$bad = @()
foreach ($p in $shop.wheel_hashes.PSObject.Properties) {
    $whl = Join-Path $InstallDir "wheels\$($p.Name)"
    if (-not (Test-Path $whl)) { $bad += "missing $($p.Name)"; continue }
    $h = (Get-FileHash $whl -Algorithm SHA256).Hash.ToLower()
    if ($h -ne $p.Value) { $bad += "fingerprint mismatch $($p.Name)" }
}
if ($bad.Count -gt 0) {
    Say " ! The package shelf failed its safety check ($($bad.Count) problem(s)).
   The Workshop will still work, but the Package Shop stays closed.
   Please tell the person who gave you this stick."
    Note "SHELF CHECK FAILED: $($bad -join '; ')"
} else {
    Note "Shelf check: all $($shop.wheel_hashes.PSObject.Properties.Name.Count) wheels match their locked SHA256 fingerprints"
    Say "        shelf verified: every package matches its locked fingerprint."
}
Note "App installed to $InstallDir"

# ---- 5. Desktop shortcuts ------------------------------------------------
Say " [5/5] Creating desktop shortcuts..."
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut("$([Environment]::GetFolderPath('Desktop'))\Pip's Coding Workshop.lnk")
$lnk.TargetPath = Join-Path $InstallDir "PipsCodingWorkshop.exe"
$lnk.WorkingDirectory = $InstallDir
$lnk.Save()
$thonnyExe = Join-Path $env:LOCALAPPDATA "Programs\Thonny\thonny.exe"
if (Test-Path $thonnyExe) {
    $lnk2 = $shell.CreateShortcut("$([Environment]::GetFolderPath('Desktop'))\Thonny.lnk")
    $lnk2.TargetPath = $thonnyExe
    $lnk2.Save()
}
Note "Shortcuts created"

Say @"

 ============================================
   All done!
 ============================================

 Two new shortcuts are on the desktop:

   Pip's Coding Workshop  - where the lessons and the tutor live
   Thonny                 - where she writes her code

 She starts by opening Pip's Coding Workshop. Pip takes it from there.

 FOR YOU: please read PARENT_GUIDE.txt (it's next to this installer).
 It explains what this is, what it can and can't protect against, and
 where to find the activity log written for you.

 A detailed record of this installation is in install-report.txt.

"@
