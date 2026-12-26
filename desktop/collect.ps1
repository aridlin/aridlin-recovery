# Inventory only. Keep the output independent of display language and code page.
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$ErrorActionPreference = 'SilentlyContinue'
$WarningPreference = 'SilentlyContinue'
$os = Get-CimInstance Win32_OperatingSystem
$fw = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control' -Name PEFirmwareType).PEFirmwareType
$firmware = switch ($fw) { 1 {'BIOS'} 2 {'UEFI'} default {'Firmware unknown'} }
$drives = foreach ($d in Get-Disk) {
    $parts = foreach ($p in (Get-Partition -DiskNumber $d.Number)) {
        $v = $p | Get-Volume
        $letter = if ("$($p.DriveLetter)" -match '^[A-Za-z]$') { "$($p.DriveLetter):" }
        $title = if ($letter) { $letter } else { "Partition $($p.PartitionNumber)" }
        @{
            name=$title; type='part'; size=$p.Size; start=($p.Offset / 512)
            parttype=("$($p.GptType)").Trim('{}'); fstype="$($v.FileSystem)"
            ro=$p.IsReadOnly; free=$v.SizeRemaining; volume=$letter; status="$($v.HealthStatus)"
        }
    }
    @{
        name="Disk $($d.Number)"; type='disk'; size=$d.Size; model=$d.FriendlyName
        ro=$d.IsReadOnly; tran="$($d.BusType)"; children=@($parts)
        health=@{windows="$($d.HealthStatus)"}
    }
}
$links=@{}
foreach ($n in Get-NetAdapter) { $links[$n.Name]="$($n.Status)".ToLowerInvariant() }
@{
    os='Windows'; kernel=$os.Version; firmware=$firmware
    cpu=(Get-CimInstance Win32_Processor | Select-Object -First 1).Name
    threads=[Environment]::ProcessorCount
    memory=@{MemTotal=$os.TotalVisibleMemorySize; MemAvailable=$os.FreePhysicalMemory}
    gpu=@(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name })
    usb=@(Get-CimInstance Win32_USBHub | ForEach-Object { "USB ID $($_.Name)" })
    batteries=@(Get-CimInstance Win32_Battery | ForEach-Object {
        @{name=$_.Name; charge=$_.EstimatedChargeRemaining; health=$null; status=$_.Status; cycles=$null}
    })
    links=$links; sensors=@(); disks=@($drives)
} | ConvertTo-Json -Depth 7 -Compress
