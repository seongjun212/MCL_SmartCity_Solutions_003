param(
  [ValidateRange(60, 28800)][int]$DurationSeconds = 300,
  [string]$ApiBaseUrl = 'http://127.0.0.1:8000'
)

$ErrorActionPreference = 'Stop'
$headers = @{ 'x-mcl-role' = 'developer' }
$zoneIds = @('ZONE-A', 'ZONE-B', 'ZONE-C')
Invoke-RestMethod -Method Post -Headers $headers "$ApiBaseUrl/scenarios/abc-revalidation/start" | Out-Null

$started = Get-Date
$deadline = $started.AddSeconds($DurationSeconds)
$samples = @()
while ((Get-Date) -lt $deadline) {
  # The API is zone-scoped. Treat these consecutive reads as one sample window
  # and deduplicate IDs within that window; never add minima from separate samples.
  $zoneAircraftCounts = [ordered]@{}
  $zoneCursors = [ordered]@{}
  $uniqueAircraftIds = @{}
  $referenceSnapshot = $null
  foreach ($zoneId in $zoneIds) {
    $snapshot = Invoke-RestMethod "$ApiBaseUrl/zones/$zoneId/snapshot"
    if ($null -eq $referenceSnapshot) { $referenceSnapshot = $snapshot }
    $zoneCursors[$zoneId] = $snapshot.cursor
    $zoneAircraftCounts[$zoneId] = @($snapshot.aircraft).Count
    foreach ($aircraft in @($snapshot.aircraft)) {
      $uniqueAircraftIds[$aircraft.aircraft_id] = $true
    }
  }
  $samples += [pscustomobject]@{
    sampled_at = (Get-Date).ToUniversalTime().ToString('o')
    cursor = $zoneCursors['ZONE-A']
    zone_cursors = $zoneCursors
    zone_aircraft_counts = $zoneAircraftCounts
    total_unique_aircraft_count = $uniqueAircraftIds.Count
    delayed_seconds = $referenceSnapshot.quality.delayed_seconds
    stale_seconds = $referenceSnapshot.quality.stale_seconds
  }
  Start-Sleep -Seconds 5
}

$cursorAdvanced = (($samples | Select-Object -ExpandProperty cursor | Select-Object -Unique).Count -gt 1)
$result = [pscustomobject]@{
  started_at = $started.ToUniversalTime().ToString('o')
  duration_seconds = $DurationSeconds
  samples = $samples.Count
  cursor_advanced = $cursorAdvanced
  minimum_total_aircraft_count = ($samples | Measure-Object -Property total_unique_aircraft_count -Minimum).Minimum
  zone_aircraft_observations = @($samples | Select-Object sampled_at, zone_aircraft_counts, total_unique_aircraft_count)
  delayed_seconds = $samples[0].delayed_seconds
  offline_seconds = $samples[0].stale_seconds
}
$result | ConvertTo-Json
if (-not $cursorAdvanced -or $result.minimum_total_aircraft_count -lt 15 -or $result.delayed_seconds -ne 5 -or $result.offline_seconds -ne 15) { exit 1 }
