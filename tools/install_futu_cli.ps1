# install_futu_cli.ps1 —— 在 GitHub release 下载被墙/超时时，用镜像安装 futu-cli
#
# 用法（在你自己的 PowerShell 里运行，不要在受限沙箱里）：
#   powershell -ExecutionPolicy Bypass -File .\install_futu_cli.ps1
#   powershell -ExecutionPolicy Bypass -File .\install_futu_cli.ps1 -ZipPath C:\Users\SYJ-LSS\Downloads\futu_v0.8.0_windows_amd64.zip
#
# 功能：
#   1) 依次尝试多个 GitHub 镜像下载 v0.8.0 Windows 版（4.77MB）
#   2) 用官方 sha256 校验（CD3BDFEE...），失败则中止
#   3) 解压 futu.exe 到 %LOCALAPPDATA%\FutuCLI\bin，并加入用户 PATH
#   4) 清理 npm 安装失败残留的悬空启动器（%APPDATA%\npm\futu / futu.cmd / futu.ps1）
#   5) 打印 futu version 验证

param(
    [string]$Version = "v0.8.0",
    [string]$ZipPath = "",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Asset = "futu_${Version}_windows_amd64.zip"
$ExpectedSha256 = "CD3BDFEE04B030BC6D3841696108173085E89CA92F13E051155D0D1C0A1B4CD3"
$InstallDir = Join-Path $env:LOCALAPPDATA "FutuCLI\bin"
$Temp = Join-Path ([IO.Path]::GetTempPath()) ("futu-install-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $Temp | Out-Null

$mirrors = @(
    "https://ghfast.top",
    "https://gh-proxy.com",
    "https://ghproxy.net",
    "https://gh.llkk.cc",
    "https://github.moeyy.xyz",
    "https://hub.gitmirror.com",
    "https://ghproxy.cc"
)
$direct = "https://github.com/FutunnOpen/futu-cli/releases/download/$Version/$Asset"

function Get-Asset([string]$url, [string]$dest) {
    Write-Host "尝试: $url" -ForegroundColor Cyan
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $dest -TimeoutSec 120
        if ((Get-Item $dest).Length -gt 1000000) { return $true }
        Write-Host "  文件太小，疑似失败" -ForegroundColor Yellow
        return $false
    } catch {
        Write-Host "  失败: $($_.Exception.Message)" -ForegroundColor Yellow
        return $false
    }
}

try {
    $zip = if ($ZipPath) { $ZipPath } else { Join-Path $Temp $Asset }

    if (-not $ZipPath) {
        $ok = $false
        foreach ($m in $mirrors) {
            if (Get-Asset "$m/$direct" $zip) { $ok = $true; break }
        }
        if (-not $ok -and (Get-Asset $direct $zip)) { $ok = $true }
        if (-not $ok) {
            throw "所有镜像与直连均失败。请用浏览器挂代理/VPN 下载 $direct，然后带 -ZipPath 重新运行本脚本。"
        }
    }

    $hash = (Get-FileHash -Algorithm SHA256 -Path $zip).Hash
    Write-Host "sha256: $hash"
    if ($hash -ne $ExpectedSha256) {
        throw "sha256 与官方不一致（期望 $ExpectedSha256），已中止。"
    }
    Write-Host "sha256 校验通过" -ForegroundColor Green

    if ($DryRun) { Write-Host "DryRun：校验通过，不安装。"; return }

    $unpack = Join-Path $Temp "unpack"
    Expand-Archive -Path $zip -DestinationPath $unpack -Force
    $exe = Join-Path $unpack "futu.exe"
    if (!(Test-Path $exe)) { throw "压缩包里没有 futu.exe" }

    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    Copy-Item $exe (Join-Path $InstallDir "futu.exe") -Force
    Write-Host "已安装到 $InstallDir\futu.exe" -ForegroundColor Green

    # 清理 npm 失败残留启动器（它们指向已删除的包，会导致 `futu` 报 Cannot find module）
    $npmBin = Join-Path $env:APPDATA "npm"
    foreach ($n in @("futu", "futu.cmd", "futu.ps1")) {
        $p = Join-Path $npmBin $n
        if (Test-Path $p) { Remove-Item $p -Force; Write-Host "已清理残留启动器 $p" }
    }

    # 加入用户 PATH（重启终端生效）
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (($userPath -split ";") -notcontains $InstallDir) {
        [Environment]::SetEnvironmentVariable("Path", "$InstallDir;$userPath", "User")
        Write-Host "已把 $InstallDir 加入用户 PATH（新开终端生效）" -ForegroundColor Green
    }

    Write-Host "`n=== 验证 ===" -ForegroundColor Cyan
    & (Join-Path $InstallDir "futu.exe") version
    Write-Host "`n下一步（新开一个 PowerShell）：futu config init ; futu auth login ; futu check" -ForegroundColor Cyan
}
finally {
    Remove-Item -Recurse -Force $Temp -ErrorAction SilentlyContinue
}
