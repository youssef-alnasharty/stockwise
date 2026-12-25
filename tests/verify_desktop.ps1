param(
    [Parameter(Mandatory)][int]$Port,
    [Parameter(Mandatory)][string]$Bin
)
$ErrorActionPreference = 'Stop'
[void][Reflection.Assembly]::LoadFrom((Join-Path $Bin 'Microsoft.PowerBI.AdomdClient.dll'))
$db = [Microsoft.AnalysisServices.AdomdClient.AdomdConnection]::new("Data Source=localhost:$Port;Connect Timeout=5")
$db.Open()
function Test-StockWiseRow([string]$Name, [string]$Query, [array]$Expected) {
    $cmd = $db.CreateCommand()
    $cmd.CommandText = "EVALUATE $Query"
    $r = $cmd.ExecuteReader()
    try {
        if (!$r.Read() -or $r.FieldCount -ne $Expected.Count) {throw "Unexpected row shape in $Name"}
        $values = for ($i=0; $i -lt $r.FieldCount; $i++) {
            if ($r.IsDBNull($i)) {
                if ($null -ne $Expected[$i]) {throw "$Name field $i is blank"}
                'BLANK'
            } else {
                if ($null -eq $Expected[$i] -or [Math]::Abs([double]$r[$i]-$Expected[$i]) -gt 0.000001) {
                    throw "$Name field $i got $($r[$i]) expected $($Expected[$i])"
                }
                $r[$i]
            }
        }
        if ($r.Read()) {throw "Multiple rows in $Name"}
        Write-Output "$Name OK  $($values -join ' | ')"
    } finally { $r.Close() }
}
try {
    Test-StockWiseRow 'Network' 'ROW("n",[Pair Days],"slots",[Monitored Hours],"f",[Flagged Hours],"a",[Affected Days],"full",SUM(FactDaily[full_window]),"daily",[Observed Sales Norm],"window",[Window Sales Norm],"mixed",[Mixed Hours])' @(4500000,72000000,14311536,1992006,181791,4493660.787,4277534.387,417269)
    $queue = 'ROW("r",[Rising Pairs],"p",[Persistent Pairs],"b",[Both Rules],"a",[Unique Alerts],"short",[Weekly Shortlist])'
    Test-StockWiseRow 'Queue' $queue @(8271,350,39,8582,173)
    Test-StockWiseRow 'City 03' "CALCULATETABLE($queue,DimCity[city_id]=3)" @(414,43,3,454,10)
    Test-StockWiseRow 'City rate' 'CALCULATETABLE(ROW("rate",100*[Stockout Hour Share]),DimCity[city_id]=3)' @(22.560108)
    Test-StockWiseRow 'Fixed queue with date filter' 'CALCULATETABLE(ROW("rate",100*[Stockout Hour Share],"q",[Unique Alerts]),DimDate[day_key]>=DATE(2024,6,19))' @(18.568929,8582)
    Test-StockWiseRow 'SKU 751' 'CALCULATETABLE(ROW("prev",MAX(Weekly[prior_h]),"now",MAX(Weekly[current_h]),"peers",MAX(Weekly[sku_stores_full])),DimStore[store_id]=636,DimProduct[product_id]=751)' @(3,112,4)
    Test-StockWiseRow 'Hour 21' 'CALCULATETABLE(ROW("f",SUM(FactHour[flagged]),"n",SUM(FactHour[n])),FactHour[hour_start]=21)' @(1844521,4500000)
    Test-StockWiseRow 'Unsupported product and grid totals' 'CALCULATETABLE(ROW("mixed",[Mixed Hours],"grid",[Grid Rising]),DimProduct[product_id]=751)' @(417269,$null)
    Test-StockWiseRow 'Multi-city grid' 'CALCULATETABLE(ROW("grid",[Grid Rising]),DimCity[city_id] IN {1,3},Sensitivity[min_days]=3,Sensitivity[extra_h]=16)' @(,$null)
    Test-StockWiseRow 'No bad city-days' 'ROW("mismatch",COUNTROWS(FILTER(CROSSJOIN(VALUES(DimCity[city_id]),VALUES(DimDate[day_key])),[Monitored Hours]<>CALCULATE(SUM(FactHour[n])) || [Flagged Hours]<>CALCULATE(SUM(FactHour[flagged]))))+0)' @(0)
    foreach ($row in (Import-Csv "$PSScriptRoot/../aggregates/sensitivity.csv")) {
        $scope = if ($row.scope_id -eq '-1') {''} else {",DimCity[city_id]=$($row.scope_id)"}
        $cell = 'ROW("n",[Grid Pairs],"r",[Grid Rising],"p",[Grid Persistent],"b",[Grid Overlap],"u",[Grid Unique],"i",[Grid Shared],"k",[Grid Union],"j",[Grid Jaccard])'
        Test-StockWiseRow "Grid $($row.scope_id) $($row.min_days) $($row.extra_h)" "CALCULATETABLE($cell,Sensitivity[min_days]=$($row.min_days),Sensitivity[extra_h]=$($row.extra_h)$scope)" @($row.support,$row.rising_count,$row.persistent_count,$row.overlap_count,$row.distinct_alerts,$row.top_intersection,$row.top_union,$row.jaccard)
    }
} finally { $db.Close() }

