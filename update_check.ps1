# A whole update in the real app, on GitHub's Windows, as a person does it: "asked" at the station or "afar" on the web
# page. The program that updates is this version's own, built with the number before it, so that the released installer
# is newer. Only this machine is told that loolitech.com is itself: the offer comes from offer.json. Invented station.
param([string]$Way, [string]$New, [string]$NewHash, [string]$Before)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONPYCACHEPREFIX = "$env:RUNNER_TEMP\pycache"
$root = "$env:LOCALAPPDATA\com.loolitech.fuel\bundle"
$data = "$env:LOCALAPPDATA\LooliTech Fuel Station"
$program = "$env:ProgramFiles\LooliTech Fuel"
$exe = "$program\loolitech-fuel.exe"
$pg = "$root\runtime\pgsql\bin"
$shots = "$env:RUNNER_TEMP\shots"
New-Item -ItemType Directory -Force $shots | Out-Null
# A window a person can see: visible, with a title and a normal size. (Process.MainWindowHandle also counts an
# invisible helper window the app always has, so it cannot tell an open app from a hidden one.)
Add-Type @'
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public static class Win {
  delegate bool Each(IntPtr h, IntPtr l);
  public struct Rect { public int L, T, R, B; }
  [DllImport("user32.dll")] static extern bool EnumWindows(Each e, IntPtr l);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out Rect r);
  [DllImport("user32.dll")] public static extern IntPtr GetShellWindow();
  public static string[] Shown(uint pid) {
    var found = new List<string>();
    EnumWindows((h, l) => {
      uint p; Rect r; var s = new StringBuilder(200);
      GetWindowThreadProcessId(h, out p); GetWindowRect(h, out r); GetWindowText(h, s, 200);
      if (p == pid && IsWindowVisible(h) && s.Length > 0 && r.R - r.L >= 300 && r.B - r.T >= 300)
        found.Add(s + " " + (r.R - r.L) + "x" + (r.B - r.T));
      return true;
    }, IntPtr.Zero);
    return found.ToArray();
  }
}
'@
function Say($text) { Write-Host "$(Get-Date -Format HH:mm:ss) CHECK $text" }
function Shot($name) {
  try {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $image = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    [System.Drawing.Graphics]::FromImage($image).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $image.Save("$shots\$name.png")
  } catch { Write-Host "No picture: $_" }
}
function Apps { Get-CimInstance Win32_Process -Filter "Name='loolitech-fuel.exe'" }
function State {
  $apps = @(Apps)
  if (!$apps.Count) { return 'closed' }
  foreach ($a in $apps) { if ([Win]::Shown([uint32]$a.ProcessId).Length) { return 'window' } }
  return 'hidden'
}
function WaitState($wanted, $seconds) {
  $end = (Get-Date).AddSeconds($seconds)
  while ((State) -ne $wanted -and (Get-Date) -lt $end) { Start-Sleep 1 }
  return State
}
function Conf($key) { [regex]::Match((Get-Content "$data\odoo.conf" -Raw), "(?m)^$key = (.+?)\r?$").Groups[1].Value }
function WaitStation($what, $seconds) {
  $end = (Get-Date).AddSeconds($seconds)
  while ((Get-Date) -lt $end) {
    try { if ((Invoke-WebRequest "http://127.0.0.1:$(Conf 'http_port')/web/login" -TimeoutSec 60).StatusCode -eq 200) { Say "${what}: the station answers"; return } } catch { }
    Start-Sleep 2
  }
  throw "${what}: the station did not answer"
}
function Sql($sql) {
  $kept = $env:PGPASSWORD
  $env:PGPASSWORD = (Get-Content "$data\db-password" -Raw).Trim()
  & "$pg\psql.exe" -h 127.0.0.1 -p (Conf 'db_port') -U odoo -d loolitech_fuel -v ON_ERROR_STOP=1 -Atc $sql
  $failed = $LASTEXITCODE
  if ($kept) { $env:PGPASSWORD = $kept } else { Remove-Item Env:PGPASSWORD }
  if ($failed) { throw "SQL failed: $sql" }
}
# The desktop starts the app after an update and hands on the computer's settings: start it anew after a change.
function NewDesktop {
  Get-Process explorer -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep 2
  for ($i = 0; $i -lt 15 -and [Win]::GetShellWindow() -eq [IntPtr]::Zero; $i++) { Start-Sleep 1 }
}
function CloseApp {
  # The app ends every program it started when it ends (one job object).
  if (Test-Path "$data\pgdata\postmaster.pid") { & "$pg\pg_ctl.exe" -D "$data\pgdata" -m fast -w stop }
  @(Apps) | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
function OneWindow($what) {
  $state = WaitState 'window' 90
  Shot ($what -replace '\W+', '-')
  if ($state -ne 'window') { throw "${what}: after 90 seconds LooliTech Fuel is $state" }
  Start-Sleep 15
  $apps = @(Apps)
  if ($apps.Count -ne 1) { throw "${what}: $($apps.Count) copies run" }
  if ($apps[0].CommandLine -match '--background') { throw "${what}: still started hidden: $($apps[0].CommandLine)" }
  $version = (Get-Item $exe).VersionInfo.ProductVersion
  Say "${what}: window open, $([Win]::Shown([uint32]$apps[0].ProcessId) -join ', '), version $version, one copy"
}
function Version { (Get-Item $exe).VersionInfo.ProductVersion }
function HasTask { schtasks.exe /Query /TN 'LooliTech Fuel update' 2>$null | Out-Null; $LASTEXITCODE -eq 0 }
# The side that runs as administrator, by itself. GitHub's Windows gives administrator rights without the question.
function Side($arguments) { (Start-Process $exe -ArgumentList $arguments -Wait -PassThru).ExitCode }
function Outcome { Get-Content "$program\update\outcome.json" -Raw | ConvertFrom-Json }
# An update handed over by hand: $setup is what was "downloaded".
function HandOver($setup, $app) {
  $dir = "$env:TEMP\LooliTech Fuel-$New-updater-$app-$(Get-Random)"
  New-Item -ItemType Directory $dir | Out-Null
  Copy-Item $setup "$dir\LooliTech Fuel-$New-installer.exe"
  $ready = @{ folder = $dir; version = $New; signature = $offer.platforms.'windows-x86_64'.signature; pid = $app } | ConvertTo-Json
  [IO.File]::WriteAllText("$data\update-ready.json", $ready)
  $code = Side @('--install-update', "`"$data`"", "`"$dir`"", "$app")
  Remove-Item "$data\update-ready.json"
  $told = Outcome
  if ($told.folder -ne $dir) { throw 'The outcome is about another update' }
  @{ code = $code; error = $told.error }
}
try {
  $name = "LooliTech-Fuel-$New-Windows-x64-Setup.exe"
  curl.exe -fLsS --retry 3 "https://github.com/ahmethroble/loolitech-fuel-releases/releases/download/loolitech-fuel-v$New/$name" -o $name
  if ((Get-FileHash $name).Hash -ne $NewHash) { throw 'Unexpected download' }
  $offer = Get-Content offer.json -Raw | ConvertFrom-Json
  if ($offer.version -ne $New) { throw 'The offer is for another version' }
  foreach ($where in 'Process', 'User', 'Machine') {
    foreach ($key in @([Environment]::GetEnvironmentVariables($where).Keys) -match '^PG') {
      Write-Host "removed $key ($where)"
      [Environment]::SetEnvironmentVariable($key, [NullString]::Value, $where)
    }
  }
  # $null would leave them empty, and an empty one counts too.
  foreach ($where in 'Process', 'User', 'Machine') {
    if (@([Environment]::GetEnvironmentVariables($where).Keys) -match '^PG') { throw "PostgreSQL settings left ($where)" }
  }
  NewDesktop
  # The installer opens the app through the signed-in person's desktop.
  if ([Win]::GetShellWindow() -eq [IntPtr]::Zero) { Say 'no Windows desktop yet: starting it'; Start-Process explorer.exe; Start-Sleep 10 }
  Say "Windows desktop: $([Win]::GetShellWindow() -ne [IntPtr]::Zero)"
  # This machine only: loolitech.com is here, with a certificate this machine trusts.
  $cert = New-SelfSignedCertificate -DnsName loolitech.com -CertStoreLocation Cert:\LocalMachine\My -KeyExportPolicy Exportable
  $word = ConvertTo-SecureString 'check' -AsPlainText -Force
  Export-PfxCertificate $cert -FilePath feed.pfx -Password $word | Out-Null
  Import-PfxCertificate feed.pfx -CertStoreLocation Cert:\LocalMachine\Root -Password $word | Out-Null
  $openssl = "$env:ProgramFiles\Git\usr\bin\openssl.exe"
  & $openssl pkcs12 -in feed.pfx -passin pass:check -nodes -out feed.pem
  if ($LASTEXITCODE) { throw 'No certificate' }
  New-Item -ItemType Directory -Force feed\loolitech-fuel | Out-Null
  Copy-Item offer.json feed\loolitech-fuel\latest.json
  Set-Content feed.py @"
import http.server, ssl
from functools import partial
c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain('feed.pem')
s = http.server.ThreadingHTTPServer(('127.0.0.1', 443), partial(http.server.SimpleHTTPRequestHandler, directory='feed'))
s.socket = c.wrap_socket(s.socket, server_side=True); s.serve_forever()
"@
  Add-Content "$env:SystemRoot\System32\drivers\etc\hosts" "`r`n127.0.0.1 loolitech.com"
  $python = (Get-Command python).Source
  Start-Process $python -ArgumentList 'feed.py' -WindowStyle Hidden -RedirectStandardError feed.log
  Start-Sleep 3
  $seen = (Invoke-RestMethod 'https://loolitech.com/loolitech-fuel/latest.json').version
  if ($seen -ne $New) { throw "The offer does not arrive: $seen" }
  Say "offered on this machine: $seen"

  $setup = Start-Process ".\$name" -ArgumentList '/S' -Wait -PassThru
  if ($setup.ExitCode) { throw "Install exit $($setup.ExitCode)" }
  Expand-Archive app-before.zip before
  Copy-Item before\loolitech-fuel.exe $exe -Force
  if ((Version) -notmatch "^$([regex]::Escape($Before))") { throw "Not the program with the number before: $(Version)" }
  # Windows must list that version as installed, as on a real station: otherwise the app rightly waits for an
  # installer that did not finish (reopen.rs, wait_until_installed).
  $listed = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\LooliTech Fuel'
  if ((Get-ItemProperty $listed).DisplayVersion -ne $New) { throw 'The installer did not list its version' }
  Set-ItemProperty $listed DisplayVersion $Before
  # The window's debugging port, for the clicks (not in the new version: Windows opens that one).
  $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = '--remote-debugging-port=9222 --remote-allow-origins=*'
  Start-Process $exe
  if ((WaitState 'window' 60) -ne 'window') { throw 'A normal start shows no window' }
  for ($i = 0; $i -lt 180 -and !((Test-Path "$root\.unpacked") -and (Test-Path "$data\odoo.conf")); $i++) { Start-Sleep 1 }
  Start-Sleep 5
  CloseApp
  Start-Sleep 3
  [IO.File]::WriteAllText("$data\.pw", (Get-Content "$data\db-password" -Raw).Trim())
  & "$pg\initdb.exe" -D "$data\pgdata" -U odoo --auth=scram-sha-256 -E UTF8 --locale=C "--pwfile=$data\.pw"
  if ($LASTEXITCODE) { throw 'initdb failed' }
  Remove-Item "$data\.pw"
  Add-Content "$data\pgdata\postgresql.conf" "`nlisten_addresses = '127.0.0.1'`nunix_socket_directories = ''"
  & "$pg\pg_ctl.exe" -D "$data\pgdata" -l "$data\logs\postgres.log" -o "-p $(Conf 'db_port')" -w start
  if ($LASTEXITCODE) { throw 'PostgreSQL start failed' }
  Push-Location "$root\runtime\odoo"
  & "$root\runtime\python\python.exe" odoo-bin server -c "$data\odoo.conf" -d loolitech_fuel -i fuel_station_purchase --without-demo=all --stop-after-init --no-http --log-level=warn
  if ($LASTEXITCODE) { throw 'Station not made' }
  Pop-Location
  Sql "insert into ir_config_parameter (key,value) values ('check.kept','yes')"
  $module = "select latest_version from ir_module_module where name='fuel_station' and state='installed'"
  Say "station made with fuel_station $(Sql $module)"
  & "$pg\pg_ctl.exe" -D "$data\pgdata" -m fast -w stop
  Start-Process $exe
  OneWindow "the program of $Before"
  WaitStation "the program of $Before" 400
  $app = @(Apps)[0].ProcessId

  # What runs as administrator refuses a file that was changed, and says so; nothing is installed.
  $bytes = [IO.File]::ReadAllBytes("$PWD\$name")
  $bytes[200000000] = $bytes[200000000] -bxor 1
  [IO.File]::WriteAllBytes("$PWD\changed.exe", $bytes)
  $bytes = $null
  $r = HandOver "$PWD\changed.exe" $app
  if ($r.code -eq 0 -or $r.error -notmatch "not LooliTech's") { throw "A changed installer was not refused: $($r.code) $($r.error)" }
  if (Test-Path "$program\update\*-installer.exe") { throw 'The changed installer was kept' }
  if ((Version) -notmatch "^$([regex]::Escape($Before))" -or @(Apps).Count -ne 1) { throw 'The refused update changed something' }
  Say "a changed installer is refused: $($r.error)"

  # The update itself.
  node update_check.mjs $Way (Conf 'http_port') $New
  if ($LASTEXITCODE) { throw 'The update did not go as it should' }
  $end = (Get-Date).AddSeconds(300)
  while ((Version) -notmatch "^$([regex]::Escape($New))" -and (Get-Date) -lt $end) { Start-Sleep 2 }
  if ((WaitState 'window' 240) -ne 'window') { throw "LooliTech Fuel is $(State) after the update" }
  OneWindow "updated, $Way"
  if ((Version) -notmatch "^$([regex]::Escape($New))") { throw "Not the new version: $(Version)" }
  if ((Get-ItemProperty $listed).DisplayVersion -ne $New) { throw 'Windows still lists the version before' }
  WaitStation "updated, $Way" 400
  if ((Sql "select value from ir_config_parameter where key='check.kept'") -ne 'yes') { throw 'Station data lost' }
  if ((Outcome).error) { throw "Outcome: $((Outcome).error)" }
  if (!(Get-ChildItem "$data\backups" -Recurse -File)) { throw 'No backup before the update' }
  $log = Get-Content "$data\logs\update.log" -Raw
  Write-Host $log
  foreach ($line in 'waiting: somebody is taking photos', 'the installer is checked', "$New opened after the update") {
    if ($log -notmatch [regex]::Escape($line)) { throw "Not in the log: $line" }
  }
  Say "updated from $Before to $New ($Way); the station's data and a backup are there"

  # The same version again is refused.
  $app = @(Apps)[0].ProcessId
  $r = HandOver "$PWD\$name" $app
  if ($r.code -eq 0 -or $r.error -notmatch 'is not newer') { throw "The same version was not refused: $($r.code) $($r.error)" }
  Say "the same version is refused: $($r.error)"

  if ($Way -eq 'afar') {
    if (!(HasTask) -or !(Test-Path "$program\update\allowed.json")) { throw 'The permission did not stay after the update' }
    Say 'the permission stays after the update: no question next time'
    if ((Side @('--forbid-updates')) -ne 0 -or (HasTask) -or (Test-Path "$program\update\allowed.json")) { throw 'Not switched off' }
    Say 'switched off: the task is gone'
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    if ((Side @('--allow-updates', "`"$data`"", $sid)) -ne 0 -or !(HasTask)) { throw 'Not switched on again' }
  } elseif (HasTask) { throw 'An update at the station made the task for updates from afar' }
  $open = (icacls "$program\update") -join "`n"
  Write-Host $open
  if ($open -match '(Users|Everyone|Authenticated Users):[^\n]*\((F|M|W)\)') { throw 'People without rights can write to the folder' }

  CloseApp
  Start-Sleep 3
  $gone = Start-Process "$program\uninstall.exe" -ArgumentList '/S' -Wait -PassThru
  for ($i = 0; $i -lt 90 -and (Test-Path $exe); $i++) { Start-Sleep 1 }
  Start-Sleep 5
  if ((Test-Path $exe) -or (HasTask) -or (Test-Path "$program\update")) { throw 'Something is left after uninstalling' }
  if (!(Test-Path "$data\pgdata\PG_VERSION")) { throw 'Uninstalling removed the station' }
  Say 'uninstalled: the program and its task are gone, the station is kept'
  Say 'ALL OK'
  exit 0  # not the code of the last question to Windows (the task is gone = 1)
} catch {
  Shot 'failed'
  Write-Host "FAILED: $_ $($_.InvocationInfo.PositionMessage)"
  Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -match 'LooliTech|loolitech' } | ForEach-Object { Write-Host "running: $($_.Name) $($_.CommandLine)" }
  foreach ($f in "$program\update\outcome.json", 'feed.log') { if (Test-Path $f) { Write-Host "--- $f"; Get-Content $f -Tail 15 } }
  Get-ChildItem "$data\logs\*.log" -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "--- $($_.Name)"; Get-Content $_ -Tail 25 }
  exit 1
}
