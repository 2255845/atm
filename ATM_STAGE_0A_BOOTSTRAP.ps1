# ATM, этап 0А: независимый bootstrap комплекта К10. В комплект и его опись не входит.
#
# Проверяет комплект ДО запуска Python и любого файла комплекта. Сам ничего не создаёт, не исправляет и не удаляет.
# Себя НЕ подтверждает: его SHA-256 сверяет владелец командой запуска из своей записи, см. ROOT_COMMANDS.md.
# Любая ошибка, пропуск или неоднозначность: STOP, комплект не запускается.
# Используются только язык Windows PowerShell 5.1 и .NET: модули PowerShell пользователь мог бы подменить.
param([string]$BootstrapSha256, [string]$ManifestSha256, [string[]]$Command)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Trust = 'C:\Program Files\ATM-S0-Trust'
$Kit = $Trust + '\kit'
$PythonDir = 'C:\Python315'
$PythonSha256 = '095bd96a1ed7aa196be8dfd6cee4d72b947e833c3688ae48a263dafd95aac88b'
# SYSTEM, Администраторы, TrustedInstaller
$Admins = @('S-1-5-18', 'S-1-5-32-544', 'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464')
# Запись, добавление, атрибуты, удаление, смена прав и владельца, общие права записи и полного доступа
$WriteMask = 0x500D0156
$Sid = [Security.Principal.SecurityIdentifier]
$Held = [Collections.Generic.List[IO.FileStream]]::new()

function Stop-Kit([string]$Why) { throw ('STOP: ' + $Why + '. Комплект не запущен либо его итог недействителен.') }

function Assert-Protected([IO.FileSystemInfo]$Item) {
    # Ссылка, junction и любая другая точка повторной обработки запрещены. Менять объект могут только администраторы
    $Item.Refresh()
    if (-not $Item.Exists) { Stop-Kit ('нет ' + $Item.FullName) }
    if ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) { Stop-Kit ('ссылка или точка повторной обработки: ' + $Item.FullName) }
    $acl = $Item.GetAccessControl()
    if ($Admins -cnotcontains $acl.GetOwner($Sid).Value) { Stop-Kit ('владелец не администратор: ' + $Item.FullName) }
    $rules = @($acl.GetAccessRules($true, $true, $Sid))
    if ($rules.Count -eq 0) { Stop-Kit ('права не прочитаны: ' + $Item.FullName) }
    foreach ($r in $rules) {
        if ($r.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) { continue }
        if ($r.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly) { continue }
        if (($Admins -cnotcontains $r.IdentityReference.Value) -and ([int]$r.FileSystemRights -band $WriteMask)) {
            Stop-Kit ('может изменить не только администратор: ' + $Item.FullName)
        }
    }
}

function Get-ProtectedFiles([string]$Root) {
    # Полный обход. В папку входим только после проверки, что это не ссылка
    $files = [Collections.Generic.List[string]]::new()
    $queue = [Collections.Generic.Queue[string]]::new()
    $queue.Enqueue($Root)
    while ($queue.Count) {
        $dir = [IO.DirectoryInfo]::new($queue.Dequeue())
        Assert-Protected $dir
        foreach ($entry in $dir.GetFileSystemInfos()) {
            if ($entry -is [IO.DirectoryInfo]) { $queue.Enqueue($entry.FullName) }
            else { Assert-Protected $entry; $files.Add($entry.FullName) }
        }
    }
    return , $files
}

function Read-Held([string]$Path) {
    # Файл остаётся открытым до конца запуска: пока он открыт, запись, замена и удаление отклоняются
    $s = [IO.FileStream]::new($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    $Held.Add($s)
    $m = [IO.MemoryStream]::new()
    $s.CopyTo($m)
    return , $m.ToArray()
}

function Get-Sha256([byte[]]$Bytes) {
    $a = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($a.ComputeHash($Bytes)).Replace('-', '').ToLowerInvariant() } finally { $a.Dispose() }
}

function Assert-Kit {
    foreach ($p in @('C:\Program Files', $Trust)) { Assert-Protected ([IO.DirectoryInfo]::new($p)) }
    foreach ($e in [IO.DirectoryInfo]::new($Trust).GetFileSystemInfos()) {
        if (@('kit', 'bootstrap.ps1') -cnotcontains $e.Name) { Stop-Kit ('лишнее в доверенной папке: ' + $e.Name) }
        Assert-Protected $e
    }
    $files = Get-ProtectedFiles $Kit
    $bytes = Read-Held ($Kit + '\MANIFEST.sha256')
    if ((Get-Sha256 $bytes) -cne $ManifestSha256) { Stop-Kit 'опись отличается от записи владельца' }
    $want = [Collections.Generic.Dictionary[string,string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($line in [Text.Encoding]::UTF8.GetString($bytes).TrimEnd("`n").Split("`n")) {
        if ($line -cnotmatch '\A([0-9a-f]{64})  ([A-Za-z0-9_@-][A-Za-z0-9_.@-]*(?:/[A-Za-z0-9_@-][A-Za-z0-9_.@-]*)*)\z') { Stop-Kit 'опись не разобрана' }
        $want.Add($Kit + '\' + $Matches[2].Replace('/', '\'), $Matches[1])
    }
    $seen = 0
    foreach ($f in $files) {
        if ($f -ceq ($Kit + '\MANIFEST.sha256')) { continue }
        if (-not $want.ContainsKey($f)) { Stop-Kit ('лишний файл: ' + $f) }
        if ((Get-Sha256 (Read-Held $f)) -cne $want[$f]) { Stop-Kit ('файл отличается от описи: ' + $f) }
        $seen++
    }
    if ($seen -eq 0 -or $seen -ne $want.Count) { Stop-Kit 'в комплекте не хватает файлов' }
}

try {
    foreach ($h in @($BootstrapSha256, $ManifestSha256)) {
        if ($h -cnotmatch '\A[0-9a-f]{64}\z') { Stop-Kit 'не задан эталон из записи владельца' }
    }
    if ($null -eq $Command -or $Command.Count -eq 0) { Stop-Kit 'не задана команда' }
    foreach ($a in $Command) { if ($a -cnotmatch '\A[0-9A-Za-z.-]+\z') { Stop-Kit 'недопустимый параметр' } }
    if ($PSVersionTable.PSEdition -cne 'Desktop' -or $PSVersionTable.PSVersion.Major -ne 5) { Stop-Kit 'нужен Windows PowerShell 5.1' }
    $me = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    if ($me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Stop-Kit 'запуск с правами администратора запрещён' }
    # Сверка файла с тем, что уже исполняется. Подлинность доказывает команда запуска, а не эта строка
    if ((Get-Sha256 (Read-Held ($Trust + '\bootstrap.ps1'))) -cne $BootstrapSha256) { Stop-Kit 'bootstrap на диске отличается от записи владельца' }
    Assert-Kit
    $null = Get-ProtectedFiles $PythonDir
    if ((Get-Sha256 (Read-Held ($PythonDir + '\python.exe'))) -cne $PythonSha256) { Stop-Kit 'python.exe отличается от утверждённого' }
    if ($Command.Count -eq 1 -and $Command[0] -ceq 'verify') {
        [Console]::WriteLine('Комплект совпадает с записью владельца. Ничего не запускалось.')
        return
    }

    $i = [Diagnostics.ProcessStartInfo]::new()
    $i.FileName = $PythonDir + '\python.exe'
    $i.Arguments = '-I -S -B "' + $Kit + '\win\s0win.py" ' + ($Command -join ' ')
    $i.WorkingDirectory = $Trust
    $i.UseShellExecute = $false
    $i.EnvironmentVariables['SYSTEMROOT'] = 'C:\Windows'
    $i.EnvironmentVariables['PATH'] = 'C:\Windows\System32;C:\Windows'
    $i.EnvironmentVariables['S0_BOOT'] = $BootstrapSha256
    $p = [Diagnostics.Process]::Start($i)
    $p.WaitForExit()
    Assert-Kit
    [Console]::WriteLine('Комплект совпадал с описью до и после запуска. Код завершения: ' + $p.ExitCode + '. Это не итог проверки: итог записан в evidence.')
} finally {
    foreach ($s in $Held) { $s.Dispose() }
}
