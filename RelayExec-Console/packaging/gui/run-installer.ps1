param(
    [Parameter(Mandatory = $true)][string]$Script,
    [Parameter(Mandatory = $true)][string]$OutFile,
    [Parameter(Mandatory = $true)][string]$ArgsFile
)

$map = @{}
$obj = Get-Content -Path $ArgsFile -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($p in $obj.PSObject.Properties) { $map[$p.Name] = $p.Value }

& $Script @map *>&1 | Out-File -FilePath $OutFile -Encoding UTF8
