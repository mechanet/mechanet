# MechaNet: installs the worker's program by one command.    irm https://work.cqr3d.ru/install.ps1 | iex
# It downloads the same MechaNetSetup.exe that is given on the site and on GitHub, compares its SHA-256 with what BOTH of them say, and starts it.
# Nothing else is changed: no administrator rights, no settings of Windows. To remove the program: Settings - Apps - MechaNet.
& {
  $ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'      # the progress bar makes the download many times slower in Windows PowerShell 5
  $site = 'https://work.cqr3d.ru'; $hub = 'https://github.com/mechanet/mechanet/releases/download'
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
  if ([Environment]::OSVersion.Platform -ne 'Win32NT' -or [Environment]::OSVersion.Version.Major -lt 10 -or -not [Environment]::Is64BitOperatingSystem) { throw 'MechaNet needs Windows 10 or 11, 64 bits.' }
  function Get-Card($url) { $c = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 30 $url).Content; if ($c -is [byte[]]) { $c = [Text.Encoding]::UTF8.GetString($c) }; $c | ConvertFrom-Json }

  $card = Get-Card "$site/setup.json"
  if ("$($card.v)" -notmatch '^\d{1,4}\.\d{1,4}\.\d{1,4}$' -or "$($card.sha256)" -notmatch '^[0-9a-f]{64}$') { throw 'The site does not give the program now. Try again later.' }
  $v = $card.v; $from = @("$hub/v$v/MechaNetSetup.exe", "$site/get/MechaNetSetup.exe")
  # whoever takes over the site could change the file and its sum together, so GitHub is asked too
  $other = $null
  try { $other = Get-Card "$hub/v$v/app.json" } catch {
    if ($_.Exception.Response) { throw "GitHub does not know version $v. Nothing is installed; try again in an hour." }
    Write-Warning 'GitHub cannot be reached: the file is compared only with the sum from the site.'; $from = @("$site/get/MechaNetSetup.exe")
  }
  if ($other -and $other.sha256 -ne $card.sha256) { throw "The site and GitHub give different sums for version $v. Nothing is installed: please tell us." }

  $dir = Join-Path ([IO.Path]::GetTempPath()) ('MechaNet-' + [guid]::NewGuid().ToString('N')); $exe = Join-Path $dir 'MechaNetSetup.exe'; [void](New-Item -ItemType Directory $dir)
  try {
    $ok = $false
    foreach ($url in $from) {
      Write-Host "MechaNet $v, $([math]::Round($card.bytes / 1MB)) MB: $url"
      try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 1800 $url -OutFile $exe } catch { Write-Warning $_.Exception.Message; continue }
      if ((Get-FileHash -Algorithm SHA256 $exe).Hash -eq $card.sha256) { $ok = $true; break }
      Write-Warning 'The sum of this file is wrong, it is not started.'
    }
    if (-not $ok) { throw 'The program could not be downloaded.' }
    Write-Host "SHA-256 is right: $($card.sha256)"
    (Start-Process $exe -PassThru).WaitForExit()
  } finally { Remove-Item -Recurse -Force $dir -ErrorAction SilentlyContinue }
}
