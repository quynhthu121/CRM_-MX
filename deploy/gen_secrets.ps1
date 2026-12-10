<#
.SYNOPSIS
  Sinh file .env.deploy từ .env.deploy.example với mật khẩu/khoá ngẫu nhiên mạnh (Windows PowerShell).

.DESCRIPTION
  - Thay mọi giá trị CHANGE_ME_* bằng chuỗi ngẫu nhiên (RNG mật mã).
  - KHÔNG in mật khẩu ra màn hình; file được giới hạn quyền chỉ cho user hiện tại.
  - Không ghi đè .env.deploy đã có (mất N8N_ENCRYPTION_KEY = mất credential n8n), trừ khi thêm -Force.
  - -Local: cấu hình để test trên Docker Desktop (localhost, cổng 8081/8444, RAM hạ thấp).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File deploy\gen_secrets.ps1 -Local
#>
param(
    [switch]$Local,
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$example = Join-Path $repo '.env.deploy.example'
$target = Join-Path $repo '.env.deploy'

if ((Test-Path $target) -and -not $Force) {
    Write-Host "[gen_secrets] Đã có .env.deploy – không ghi đè (dùng -Force nếu thật sự muốn tạo lại)." -ForegroundColor Yellow
    exit 1
}

function New-RandomString([int]$Length, [string]$Alphabet) {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 1
    $sb = New-Object System.Text.StringBuilder
    $limit = 256 - (256 % $Alphabet.Length)   # loại bỏ độ lệch modulo
    while ($sb.Length -lt $Length) {
        $rng.GetBytes($bytes)
        if ($bytes[0] -lt $limit) { [void]$sb.Append($Alphabet[$bytes[0] % $Alphabet.Length]) }
    }
    $rng.Dispose()
    return $sb.ToString()
}
# Chỉ chữ + số: tránh ký tự đặc biệt làm hỏng lệnh shell/bench (mật khẩu 32 ký tự ≈ 190 bit).
$alnum = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
$hex = '0123456789abcdef'

$localMap = @{
    'DMX_DOMAIN'                 = 'localhost'
    'N8N_DOMAIN'                 = 'n8n.localhost'
    'DMX_ACME_EMAIL'             = 'test@example.com'
    'CADDY_HTTP_PORT'            = '8081'
    'CADDY_HTTPS_PORT'           = '8444'
    'N8N_PUBLIC_PORT_SUFFIX'     = ':8444'
    'MARIADB_MEM_LIMIT'          = '1g'
    'MARIADB_INNODB_BUFFER_POOL' = '512M'
    'FRAPPE_MEM_LIMIT'           = '3g'
    'N8N_MEM_LIMIT'              = '512m'
    'N8N_NODE_MAX_OLD_SPACE'     = '384'
    'DUCKDNS_TOKEN'              = ''
}

$lines = [System.IO.File]::ReadAllLines($example, [System.Text.Encoding]::UTF8)
$out = foreach ($line in $lines) {
    if ($line -match '^(N8N_ENCRYPTION_KEY)=CHANGE_ME') {
        "$($Matches[1])=$(New-RandomString 48 $hex)"
    } elseif ($line -match '^([A-Z0-9_]+)=CHANGE_ME') {
        "$($Matches[1])=$(New-RandomString 32 $alnum)"
    } elseif ($Local -and ($line -match '^([A-Z0-9_]+)=') -and $localMap.ContainsKey($Matches[1])) {
        "$($Matches[1])=$($localMap[$Matches[1]])"
    } else {
        $line
    }
}

# UTF-8 không BOM, xuống dòng LF (docker compose đọc chuẩn).
[System.IO.File]::WriteAllText($target, (($out -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))

# Giới hạn quyền: chỉ user hiện tại (bỏ kế thừa quyền của thư mục).
$me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
icacls $target /inheritance:r /grant:r "${me}:(R,W)" | Out-Null

$secretDir = Join-Path $repo 'deploy\secrets'
New-Item -ItemType Directory -Force -Path $secretDir | Out-Null

Write-Host "[gen_secrets] Đã tạo $target (mật khẩu không hiển thị)." -ForegroundColor Green
if (-not $Local) {
    Write-Host "[gen_secrets] Nhớ sửa DMX_DOMAIN, N8N_DOMAIN, DMX_ACME_EMAIL, DUCKDNS_TOKEN, TEACHER_* trong .env.deploy."
}
