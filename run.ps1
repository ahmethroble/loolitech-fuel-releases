$ErrorActionPreference='Stop'
$env:OUT="$pwd\evidence"
mkdir $env:OUT | Out-Null
$env:TESTROOT="$pwd"
$env:PYTHONUTF8='1'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONPYCACHEPREFIX="$env:RUNNER_TEMP\cache"
$env:PGHOST='127.0.0.1'
$env:PGUSER='odoo'
$env:PGPORT='56565'
$rt="$env:LOCALAPPDATA\com.loolitech.fuel\bundle"
$pg="$rt\runtime\pgsql\bin"
$cluster="$env:RUNNER_TEMP\cluster"
$py="$rt\runtime\python\python.exe"
$od="$rt\runtime\odoo"
$env:PATH="$rt\runtime\wkhtmltopdf;$env:PATH"
python -m pip install -q playwright pymupdf
if($LASTEXITCODE){throw 'browser tooling'}
$env:AUTH=[guid]::NewGuid().ToString('N')
$both=$env:SERIES -eq 'migration'
foreach($build in '0.1.35','0.1.36'){
 if(!$both -and $build -eq '0.1.35'){continue}
 $env:BUILD=$build
 $old=$build -eq '0.1.35'
 $target=if($old){'a09c16c9f6f469ae119f37e35bbf7af9984d3fca00e80aec041cc9432043610a'}else{'82ee2e9d58efc47fb9b8eb5e714293471e23949006746022452b06856f28ba8e'}
 $pkg="LooliTech-Fuel-$build-Windows-x64-Setup.exe"
 curl.exe -fsSL --retry 2 "https://github.com/ahmethroble/loolitech-fuel-releases/releases/download/loolitech-fuel-v$build/$pkg" -o $pkg
 if($LASTEXITCODE -or (Get-FileHash $pkg).Hash -ne $target){throw 'hash'}
 if((Start-Process ".\$pkg" -ArgumentList '/S' -Wait -PassThru).ExitCode){throw 'installer'}
 $exe=Get-Item "$env:ProgramFiles\LooliTech Fuel\loolitech-fuel.exe"
 if($exe.VersionInfo.ProductVersion -notlike "$build*"){throw 'binary'}
 $app=Start-Process $exe.FullName -PassThru
 for($i=0;$i -lt 180;$i++){
  if((Test-Path "$rt\.unpacked") -and (Get-Content "$rt\.unpacked") -like "$build *"){break}
  Start-Sleep 2
 }
 if($i -eq 180){throw 'unpack'}
 Start-Sleep 6
 Stop-Process -Id $app.Id -Force
 Start-Sleep 3
 if($old -or !$both){
  & "$pg\initdb.exe" -D $cluster -U odoo -E UTF8 -A trust
  if($LASTEXITCODE){throw 'init'}
 }
 & "$pg\pg_ctl.exe" -D $cluster -o '-p 56565 -h 127.0.0.1' -l "$cluster\server.log" -w start
 if($LASTEXITCODE){throw 'start'}
 pushd $od
 $common=@('--db_host=127.0.0.1','--db_port=56565','--db_user=odoo','--max-cron-threads=0','--http-interface=127.0.0.1','--http-port=18069','--log-level=critical',"--data-dir=$cluster-files","--addons-path=$od\odoo\addons,$rt\addons")
 $modes=if($old){'base'}elseif($both){'upgrade'}else{'fresh'}
 foreach($mode in $modes){
  $env:MODE=$mode
  $db=if($mode -eq 'fresh'){'clean'}else{'carry'}
  $flag='-u'
  if($mode -ne 'upgrade'){
   & "$pg\psql.exe" -d postgres -c "CREATE DATABASE $db"
   $flag='-i'
  }
  & $py odoo-bin server @common -d $db --no-http --stop-after-init --without-demo $flag fuel_station,station_desk_brand,fuel_station_purchase,fuel_station_account
  if($LASTEXITCODE){throw 'module setup'}
  $ver=& "$pg\psql.exe" -d $db -Atc "select latest_version from ir_module_module where name='fuel_station' and state='installed'"
  Write-Host "$build $target $mode module=$ver"
  if(!$old -and $ver -ne '19.0.9.120.0'){throw 'module'}
  "exec(open(r'$env:TESTROOT\audit.py', encoding='utf8').read())" | & $py odoo-bin shell @common -d $db --no-http
  if($LASTEXITCODE){throw 'shell'}
  Get-Content "$env:OUT\$mode.txt" | Select-String 'STOP|FAIL' 
 }
 if(!$both){
  $web=Start-Process $py -ArgumentList (@('odoo-bin','server','-d','clean','--db-filter=^clean$')+$common) -PassThru -NoNewWindow
  & python "$env:TESTROOT\browser.py"
  "exec(open(r'$env:TESTROOT\language.py').read())" | & $py odoo-bin shell @common -d $db --no-http
  Stop-Process -Id $web.Id -Force
  $web=Start-Process $py -ArgumentList (@('odoo-bin','server','-d','clean','--db-filter=^clean$')+$common) -PassThru -NoNewWindow
  $env:LANGUAGE_TEST='so'
  & python "$env:TESTROOT\browser.py"
  Stop-Process -Id $web.Id -Force
  $incomplete=!(Test-Path "$env:OUT\enadmin-ok.txt")
  if($env:SERIES -eq 'fresh'){
   if(!(Test-Path "$env:OUT\enCounter-ok.txt")){$incomplete=$true}
   if(!(Test-Path "$env:OUT\browser-record.txt") -or !(Select-String -Path "$env:OUT\browser-record.txt" -Pattern "approved.*270000.*270000")){$incomplete=$true}
  }
 }
 & python "$env:TESTROOT\print_checks.py"
 popd
 & "$pg\pg_ctl.exe" -D $cluster -m fast -w stop
 if($LASTEXITCODE){throw 'stop'}
}
if(!(Test-Path "$env:OUT\$mode-ok.txt")){throw 'Incomplete checks'}

if($incomplete){throw 'Browser incomplete'}
if(Select-String -Path "$env:OUT\$mode.txt" -Pattern '^(FAIL|STOP)'){throw 'Audit discrepancies'}
