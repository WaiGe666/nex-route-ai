param(
    [Parameter(Mandatory = $true)][string]$ServiceName,
    [Parameter(Mandatory = $true)][string]$PythonExe,
    [Parameter(Mandatory = $true)][string]$Script,
    [Parameter(Mandatory = $true)][string]$WorkDir,
    [Parameter(Mandatory = $true)][string]$LogDir,
    [Parameter(Mandatory = $true)][string]$OutFile
)
$xml = @"
<service>
  <id>$ServiceName</id>
  <name>$ServiceName</name>
  <description>RelayExec service</description>
  <executable>$PythonExe</executable>
  <arguments>"$Script"</arguments>
  <workingdirectory>$WorkDir</workingdirectory>
  <logpath>$LogDir</logpath>
  <logmode>rotate</logmode>
  <startmode>Automatic</startmode>
  <onfailure action="restart" delay="10 sec"/>
</service>
"@
Set-Content -Path $OutFile -Value $xml -Encoding UTF8
Write-Host "wrote $OutFile"
