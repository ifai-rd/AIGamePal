# 导入 fbx → 烹饪 → 打包成 ~mods 三件套。不会动游戏目录。
param(
  [Parameter(Mandatory=$true)][string]$UnrealRoot,
  [Parameter(Mandatory=$true)][string]$Fbx,
  [Parameter(Mandatory=$true)][string]$Name,
  [string]$Work = "D:\AI\ue"
)
$ErrorActionPreference = "Stop"
$proj = Join-Path $Work "ProjectPBZ"
$uproject = Join-Path $proj "ProjectPBZ.uproject"
New-Item -ItemType Directory -Force "$proj\Content", "$proj\Config", "$Work\out\~mods" | Out-Null
if (-not (Test-Path $uproject)) {
  '{ "FileVersion": 3, "EngineAssociation": "5.7", "Description": "AIGamePal pet assets", "Plugins": [ { "Name": "PythonScriptPlugin", "Enabled": true }, { "Name": "EditorScriptingUtilities", "Enabled": true } ] }' | Out-File $uproject -Encoding ascii
  "[/Script/Engine.RendererSettings]`r`nr.Mobile.EnableStaticAndCSMShadowReceivers=True" | Out-File "$proj\Config\DefaultEngine.ini" -Encoding ascii
  "[/Script/UnrealEd.ProjectPackagingSettings]`r`nbUseIoStore=True`r`nbUseZenStore=False" | Out-File "$proj\Config\DefaultGame.ini" -Encoding ascii
}
$cmd = Join-Path $UnrealRoot "Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$pak = Join-Path $UnrealRoot "Engine\Binaries\Win64\UnrealPak.exe"
$py = Join-Path $PSScriptRoot "import_pet.py"

& $cmd $uproject -run=pythonscript "-script=`"$py`" `"$Fbx`" $Name" -unattended -nullrhi -nosplash -stdout | Select-String "OK /Game|Error|导入失败"
& $cmd $uproject -run=Cook -TargetPlatform=Windows "-CookDir=$proj\Content\AIGamePal\$Name" -NoDefaultMaps -NoGameAlwaysCook -unattended -nullrhi -nosplash -stdout | Select-String "Success|Error|LogCook: Display: Cook"
if ($LASTEXITCODE -ne 0) { throw "烹饪失败 $LASTEXITCODE" }

$cooked = Join-Path $proj "Saved\Cooked\Windows"
$files = Get-ChildItem "$cooked\ProjectPBZ\Content\AIGamePal\$Name" -Recurse -File
$tmp = New-Item -ItemType Directory -Force (Join-Path $env:TEMP "aigp-pak-$Name")
$resp = Join-Path $tmp "response.txt"
($files | ForEach-Object { '"{0}" "../../../{1}"' -f ($_.FullName -replace '\\','/'), (($_.FullName.Substring($cooked.Length + 1)) -replace '\\','/') }) | Out-File $resp -Encoding utf8
$cn = "zzz_AIGamePal_${Name}_P"
"-Output=`"$Work\out\~mods\$cn.utoc`" -ContainerName=$cn -ResponseFile=`"$resp`"" | Out-File (Join-Path $tmp "commands.txt") -Encoding utf8
& $pak $uproject "-CreateGlobalContainer=$tmp\global.utoc" "-CookedDirectory=$cooked" "-Commands=$tmp\commands.txt" "-PackageStoreManifest=$cooked\ProjectPBZ\Metadata\packagestore.manifest" "-ScriptObjects=$cooked\ProjectPBZ\Metadata\scriptobjects.bin" -TargetPlatform=Windows -unattended
"AIGamePal $Name" | Out-File "$tmp\marker.txt" -Encoding ascii
"`"$($tmp -replace '\\','/')/marker.txt`" `"../../../ProjectPBZ/Content/AIGamePal/$Name/marker.txt`"" | Out-File "$tmp\marker-resp.txt" -Encoding ascii
& $pak "$Work\out\~mods\$cn.pak" "-Create=$tmp\marker-resp.txt"
Get-ChildItem "$Work\out\~mods\$cn.*" | Select-Object Name, Length
"BodyMeshOverride = `"/Game/AIGamePal/$Name/SM_$Name.SM_$Name`""
