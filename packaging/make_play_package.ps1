# Assembles the ready-to-play package: dist\DW3XL-DW2-Stages-TEST-Windows-x64\, its .zip and
# the one-file setup. Its names are its own: it must never end up in, or be taken for, the main game.
#
#   powershell -ExecutionPolicy Bypass -File packaging\make_play_package.ps1 -Llvm <llvm-mingw folder>
#
# It holds no code and no data of the game. "DW3XL with DW2 Stages TEST.exe" (launcher\src)
# makes the game on the player's PC, from their own disc image, with what is in game\make
# (make_engine.py): one program per squad size, from the game's own program with our patches (the
# deltas of make_elf_delta.py). check_play.py scans the result for game data and for private strings:
# your user name, PC name, profile folder, git identity and whatever -Private adds.
param(
    [Parameter(Mandatory = $true)][string]$Llvm,
    [string]$Out = '',
    [string]$Python = 'python',
    [string[]]$Private = @(),
    [switch]$NoZip
)

$ErrorActionPreference = 'Stop'
$Pack = $PSScriptRoot
$Proj = Split-Path -Parent $Pack
if (-not $Out) { $Out = Join-Path $Proj 'dist' }
$Name = 'DW3XL-DW2-Stages-TEST-Windows-x64'
$Exe = 'DW3XL with DW2 Stages TEST.exe'
$Stage = Join-Path $Out $Name
$Zip = Join-Path $Out "$Name.zip"
$BuiltGame = Join-Path $Proj 'ps2-web-recomp\games\dw3xl'

function Copy-Tree([string]$from, [string]$to) {
    & robocopy.exe $from $to /E /NFL /NDL /NJH /NJS /NP /R:1 /W:1 | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE): $from -> $to" }
}
function Copy-File([string]$from, [string]$to) {
    if (-not (Test-Path -LiteralPath $from)) { throw "missing: $from" }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $to) | Out-Null
    Copy-Item -LiteralPath $from -Destination $to -Force
}
function Run-Python([string[]]$arguments) {
    & $Python -I @arguments
    if ($LASTEXITCODE -ne 0) { throw "python failed: $($arguments[0])" }
}

Write-Host "Staging $Stage"
if (Test-Path -LiteralPath $Stage) { Remove-Item -LiteralPath $Stage -Recurse -Force }
New-Item -ItemType Directory -Force -Path $Stage | Out-Null

# 1. The program players start, Play.cmd and README.txt.
Copy-Tree (Join-Path $Pack 'play') $Stage
& $env:ComSpec /d /c "`"$Proj\launcher\build.cmd`"" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'launcher\build.cmd failed' }
Copy-File (Join-Path $Proj "build\launcher\$Exe") (Join-Path $Stage $Exe)

# 2. What makes the game on the player's PC, and the libraries it loads.
Run-Python @((Join-Path $Pack 'make_engine.py'), (Join-Path $Stage 'game\make'), '--llvm', $Llvm)
Copy-File (Join-Path $Proj 'tools\SDL2-2.32.10\lib\x64\SDL2.dll') (Join-Path $Stage 'game\SDL2.dll')
Copy-File (Join-Path $Proj 'tools\wgpu\lib\wgpu_native.dll') (Join-Path $Stage 'game\wgpu_native.dll')
Copy-File (Join-Path $Llvm 'bin\libunwind.dll') (Join-Path $Stage 'game\libunwind.dll')   # (wgpu_native.dll needs it)
foreach ($file in 'dw3_dlss.dll', 'nvngx_dlss.dll', 'dxcompiler.dll', 'dxil.dll') { Copy-File (Join-Path $Proj "tools\upscaler\$file") (Join-Path $Stage "game\$file") }   # DLSS (dlss\README.md)

# (and what makes Dynasty Warriors 2's battlefields: without -I, for numpy and Pillow of this PC)
& $Python (Join-Path $Pack 'make_dw2.py') (Join-Path $Stage 'game\dw2')
if ($LASTEXITCODE -ne 0) { throw 'make_dw2.py failed' }

# 3. The patch list the program applies while it runs, and the delta that rebuilds its patched
#    executable from the one on the player's disc. program_id.txt names the result (its SHA-256):
#    the program copies it to ready.txt once it is made, and makes it again when the two differ
#    (a newer package unzipped over an older one).
Copy-File (Join-Path $BuiltGame 'patches.txt') (Join-Path $Stage 'game\patches.txt')
Run-Python @((Join-Path $Pack 'make_elf_delta.py'), (Join-Path $BuiltGame 'disc\SLUS_206.17'), (Join-Path $BuiltGame 'patched\SLUS_206.17'), (Join-Path $Stage 'game\program.delta'))
$ids = @((Get-FileHash -LiteralPath (Join-Path $BuiltGame 'patched\SLUS_206.17') -Algorithm SHA256).Hash)
# (and what they are compiled with: a new engine makes the game again)
$ids += (Get-ChildItem -LiteralPath (Join-Path $Stage 'game\make') -Recurse -File | Where-Object { $_.FullName -notmatch '\\llvm\\' } | Sort-Object FullName | ForEach-Object { (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.Substring(0, 8) }) -join ''
$ids += (Get-Content -LiteralPath (Join-Path $Stage 'game\dw2\id.txt') -TotalCount 1).Trim()
[IO.File]::WriteAllText((Join-Path $Stage 'game\program_id.txt'), ($ids -join ',') + "`r`n", [Text.Encoding]::ASCII)

# 4. Settings: the moderate defaults (original squads).
Copy-File (Join-Path $Pack 'kit\kit\settings.default.ini') (Join-Path $Stage 'game\settings.default.ini')

# 5. Licences.
$licences = Join-Path $Stage 'LICENSES'
Copy-File (Join-Path $Proj 'ps2-web-recomp\LICENSE') (Join-Path $licences 'ps2-web-recomp-LICENSE.txt')
Copy-File (Join-Path $Proj 'ps2-web-recomp\runtime\src\ipu\NOTICE') (Join-Path $licences 'Play-NOTICE.txt')
Copy-File (Join-Path $Proj 'ps2-web-recomp\runtime\src\gs\gpu\FSR2-NOTICE') (Join-Path $licences 'FSR2-NOTICE.txt')
Copy-File (Join-Path $Proj 'ps2-web-recomp\runtime\src\chd\NOTICE') (Join-Path $licences 'ps2-native-recomp-NOTICE.txt')
Copy-File (Join-Path $Proj 'tools\SDL2-2.32.10\LICENSE.txt') (Join-Path $licences 'SDL2-LICENSE.txt')
Copy-File (Join-Path $Pack 'licenses\Apache-2.0.txt') (Join-Path $licences 'Apache-2.0.txt')
Copy-File (Join-Path $Pack 'licenses\nvidia-dlss.txt') (Join-Path $licences 'nvidia-dlss.txt')
Copy-File (Join-Path $Pack 'licenses\directx-shader-compiler.txt') (Join-Path $licences 'directx-shader-compiler.txt')
Copy-File (Join-Path $Pack 'licenses\LLVM-LICENSE.txt') (Join-Path $licences 'LLVM-LICENSE.txt')

# 6. What this package was made from.
$stamp = @("DW3XL recomp with Dynasty Warriors 2 stages, TEST VERSION, packaged $(Get-Date -Format 'yyyy-MM-dd')", "on the main project's 1.8.1 (https://github.com/Senoka/DW3XL-Recomp)",
    "SDL2 2.32.10, wgpu-native $((Get-Content -LiteralPath (Join-Path $Proj 'tools\wgpu\wgpu-native-meta\wgpu-native-git-tag') -TotalCount 1).Trim())")
[IO.File]::WriteAllLines((Join-Path $Stage 'game\VERSION.txt'), $stamp)

# 7. No game data outside the compiled program, and nothing that names you.
$strings = @($env:USERNAME, $env:COMPUTERNAME, $env:USERPROFILE, $env:USERDOMAIN) + $Private
foreach ($key in 'user.name', 'user.email') {
    $value = (& git.exe config --global $key 2>$null)
    if ($value) { $strings += $value; if ($value -match '^([^@]+)@') { $strings += $Matches[1] } }
}
$list = Join-Path ([IO.Path]::GetTempPath()) ("dw3-private-" + [Guid]::NewGuid().ToString('N') + '.txt')
[IO.File]::WriteAllLines($list, @($strings | Where-Object { $_ } | Sort-Object -Unique))
try { Run-Python @((Join-Path $Pack 'check_play.py'), $Stage, '--game', $BuiltGame, '--private-file', $list) }
finally { Remove-Item -LiteralPath $list -Force }

$files = Get-ChildItem -LiteralPath $Stage -Recurse -File
Write-Host ("Staged {0} files, {1:N1} MB" -f $files.Count, (($files | Measure-Object Length -Sum).Sum / 1MB))

if (-not $NoZip) {
    if (Test-Path -LiteralPath $Zip) { Remove-Item -LiteralPath $Zip -Force }
    Run-Python @((Join-Path $Pack 'make_zip.py'), $Stage, $Zip)
    Run-Python @((Join-Path $Pack 'make_single.py'), (Join-Path $Stage $Exe), $Zip, (Join-Path $Out "$Name-setup.exe"))
}
