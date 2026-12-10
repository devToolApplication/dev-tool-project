$ErrorActionPreference = 'Stop'

if ($env:MD_RUN_REAL_BINANCE -cne 'true') { throw 'Set MD_RUN_REAL_BINANCE=true before running the MD-034 comparison.' }
$dbName = if ($env:MD_MONGODB_DB) { $env:MD_MONGODB_DB } else { 'trade-bot-mcrs-e2e-marketdata' }
if ($dbName -cne 'trade-bot-mcrs-e2e-marketdata') { throw 'MD-034 only reads the dedicated trade-bot-mcrs-e2e-marketdata database.' }
if ([string]::IsNullOrWhiteSpace($env:MD_MONGODB_URI)) { throw 'Set MD_MONGODB_URI for the dedicated E2E MongoDB instance.' }

$startMs = [long]$env:MD_REAL_START
$endMs = [long]$env:MD_REAL_END
$intervalMs = 900000L
if ($endMs -le $startMs -or (($startMs % $intervalMs) -ne 0) -or (($endMs % $intervalMs) -ne 0)) {
  throw 'MD_REAL_START and MD_REAL_END must be increasing 15-minute UTC boundaries.'
}
if (($endMs - $startMs) -ne (30L * 24 * 60 * 60 * 1000)) {
  throw 'The MD-034 comparison window must be exactly 30 days.'
}

$expected = @{}
$cursor = $startMs
$pageCount = 0
while ($cursor -lt $endMs) {
  $url = "https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=15m&startTime=$cursor&endTime=$($endMs - 1)&limit=1000"
  $page = @(Invoke-RestMethod -Uri $url -TimeoutSec 30 -Headers @{ Accept = 'application/json' })
  if ($page.Count -eq 0) { throw "Binance returned no klines at UTC millisecond $cursor before the end of the test window." }
  foreach ($row in $page) {
    $openMs = [long]$row[0]
    $expected[[string]$openMs] = @{
      open = [double]::Parse([string]$row[1], [Globalization.CultureInfo]::InvariantCulture)
      high = [double]::Parse([string]$row[2], [Globalization.CultureInfo]::InvariantCulture)
      low = [double]::Parse([string]$row[3], [Globalization.CultureInfo]::InvariantCulture)
      close = [double]::Parse([string]$row[4], [Globalization.CultureInfo]::InvariantCulture)
      volume = [double]::Parse([string]$row[5], [Globalization.CultureInfo]::InvariantCulture)
    }
  }
  $lastOpenMs = [long]$page[-1][0]
  if ($lastOpenMs -lt $cursor) { throw 'Binance pagination did not advance.' }
  $cursor = $lastOpenMs + $intervalMs
  $pageCount++
  if ($pageCount -gt 4) { throw 'Unexpectedly many Binance pages; stop before making excess requests.' }
}

$startDay = [DateTimeOffset]::FromUnixTimeMilliseconds($startMs).UtcDateTime.ToString('yyyy-MM-dd')
$endDay = [DateTimeOffset]::FromUnixTimeMilliseconds($endMs - 1).UtcDateTime.ToString('yyyy-MM-dd')
$mongoScript = @"
const d = db.getSiblingDB("$dbName");
const docs = d.candles_m15.find({i:"BINANCE_UM:BTCUSDT", d:{`$gte:"$startDay",`$lte:"$endDay"}}, {_id:0,d:1,o:1,h:1,l:1,c:1,v:1}).toArray();
print("E2E_DATA:" + JSON.stringify(docs));
"@
$mongoOutput = @(& mongosh $env:MD_MONGODB_URI --quiet --eval $mongoScript)
$mongoExitCode = $LASTEXITCODE
if ($mongoExitCode -ne 0) { throw 'mongosh could not read candles_m15 from the dedicated E2E database.' }
$dataLine = $mongoOutput | ForEach-Object { [string]$_ } | Where-Object { $_.StartsWith('E2E_DATA:') } | Select-Object -Last 1
if (-not $dataLine) { throw 'mongosh did not return the candle bucket data marker.' }
$buckets = @(ConvertFrom-Json -InputObject $dataLine.Substring(9))

$actual = @{}
foreach ($bucket in $buckets) {
  $dayStartMs = [DateTimeOffset]::Parse("$($bucket.d)T00:00:00Z").ToUnixTimeMilliseconds()
  for ($index = 0; $index -lt 96; $index++) {
    if ($null -eq $bucket.c[$index]) { continue }
    $openMs = $dayStartMs + ($index * $intervalMs)
    if ($openMs -lt $startMs -or $openMs -ge $endMs) { continue }
    $actual[[string]$openMs] = @{
      open = [double]$bucket.o[$index]
      high = [double]$bucket.h[$index]
      low = [double]$bucket.l[$index]
      close = [double]$bucket.c[$index]
      volume = [double]$bucket.v[$index]
    }
  }
}

$differences = [System.Collections.Generic.List[string]]::new()
$tolerance = 0.00000001
foreach ($key in $expected.Keys) {
  if (-not $actual.ContainsKey($key)) {
    $differences.Add("Missing candle at openTime=$key")
    continue
  }
  foreach ($field in @('open', 'high', 'low', 'close', 'volume')) {
    $delta = [Math]::Abs([double]$expected[$key][$field] - [double]$actual[$key][$field])
    if ($delta -gt $tolerance) { $differences.Add("$field mismatch at openTime=$key (absolute delta $delta)") }
  }
}
foreach ($key in $actual.Keys) {
  if (-not $expected.ContainsKey($key)) { $differences.Add("Unexpected candle at openTime=$key") }
}

if ($differences.Count -gt 0) {
  $differences | Select-Object -First 10 | ForEach-Object { Write-Error $_ }
  throw "MD-034 failed: $($differences.Count) candle differences across $($expected.Count) Binance klines."
}

$startUtc = [DateTimeOffset]::FromUnixTimeMilliseconds($startMs).UtcDateTime.ToString('yyyy-MM-ddTHH:mm:ssZ')
$endUtc = [DateTimeOffset]::FromUnixTimeMilliseconds($endMs).UtcDateTime.ToString('yyyy-MM-ddTHH:mm:ssZ')
"PASS: $($expected.Count) BTCUSDT M15 candles match OHLCV within $tolerance from $startUtc (inclusive) to $endUtc (exclusive); $pageCount Binance pages, zero missing/extra/value differences."
