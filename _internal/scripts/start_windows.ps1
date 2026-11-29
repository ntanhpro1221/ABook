param(
    # Bấm đúp một file sách (.abook): ABook.vbs chuyển đường dẫn tới đây, app.py mở file ấy.
    [string]$OpenFile = ""
)

$ErrorActionPreference = "Stop"

$utf8 = New-Object System.Text.UTF8Encoding($false)
[Console]::InputEncoding = $utf8
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
try {
    $Host.UI.RawUI.WindowTitle = "ABook"
} catch {
    # Một số host không hỗ trợ đổi tiêu đề; việc mở app vẫn tiếp tục bình thường.
}

$InternalRoot = Split-Path -Parent $PSScriptRoot
$ProjectRoot = Split-Path -Parent $InternalRoot
$RuntimeRoot = Join-Path $InternalRoot "runtime"
$SetupMarker = Join-Path $RuntimeRoot ".setup_complete"
$Python = Join-Path $RuntimeRoot ".venv\Scripts\python.exe"
$Pythonw = Join-Path $RuntimeRoot ".venv\Scripts\pythonw.exe"
$SetupScript = Join-Path $PSScriptRoot "setup_windows.ps1"
$ShortcutScript = Join-Path $PSScriptRoot "install_windows_shortcut.ps1"
$AppScript = Join-Path $InternalRoot "app.py"
$StartupPollMilliseconds = 250
$StartupProgressIntervalSeconds = 5
$StartupWindowTimeoutSeconds = 180
$StartupReadyFile = Join-Path $RuntimeRoot ".gui_ready_$PID"
$LogsRoot = Join-Path $RuntimeRoot "logs"
$StartupLog = Join-Path $LogsRoot "startup.log"
$script:RuntimeCheckDetails = ""
$script:StartupLogger = $null

Set-Location $ProjectRoot

$env:PYTHONUTF8 = "1"
$env:ABOOK_RUNTIME = $RuntimeRoot
$env:HF_HOME = Join-Path $RuntimeRoot "models\huggingface"
$env:HF_HUB_CACHE = Join-Path $env:HF_HOME "hub"
$env:HF_HUB_DISABLE_XET = "1"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
$env:TORCH_HOME = Join-Path $RuntimeRoot "models\torch"

function Test-AppRuntime {
    $script:RuntimeCheckDetails = ""
    if (-not (Test-Path -LiteralPath $SetupMarker -PathType Leaf)) {
        $script:RuntimeCheckDetails = "Thiếu marker cài đặt: $SetupMarker"
        return $false
    }
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
        $script:RuntimeCheckDetails = "Thiếu runtime Python: $Python"
        return $false
    }
    if (-not (Test-Path -LiteralPath $Pythonw -PathType Leaf)) {
        $script:RuntimeCheckDetails = "Thiếu runtime pythonw: $Pythonw"
        return $false
    }
    $previousErrorAction = $ErrorActionPreference
    try {
        # Windows PowerShell 5.1 có thể biến stderr của native process thành terminating error.
        # Thu traceback lại để launcher tự phân loại repair thay vì thoát trước khi đọc exit code.
        $ErrorActionPreference = "Continue"
        $checkOutput = & $Python -c "import sys; from pathlib import Path; sys.path.insert(0, r'''$InternalRoot'''); from abook.runtime_contract import runtime_contract_errors; errors=runtime_contract_errors(Path(r'''$RuntimeRoot''')); assert not errors, '\n'.join(errors); import abook.gui" 2>&1
        $checkExitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousErrorAction
    }
    if ($checkExitCode -ne 0) {
        $script:RuntimeCheckDetails = ($checkOutput | Out-String).Trim()
        return $false
    }
    return $true
}

function Wait-BeforeClose {
    Write-Host "Nhấn phím bất kỳ để đóng; cửa sổ sẽ không tự đóng." -ForegroundColor Yellow
    while ($true) {
        try {
            [void][Console]::ReadKey($true)
            return
        } catch {
            Start-Sleep -Seconds 1
        }
    }
}

function Start-StartupLogging {
    if ($null -ne $script:StartupLogger -or -not (Test-Path -LiteralPath $Pythonw -PathType Leaf)) {
        return
    }
    try {
        $keeper = Join-Path $InternalRoot "abook\bounded_logs.py"
        $info = New-Object System.Diagnostics.ProcessStartInfo
        $info.FileName = $Pythonw
        $info.Arguments = "-X utf8 `"$keeper`" --log `"$StartupLog`" --stdin-log"
        $info.UseShellExecute = $false
        $info.CreateNoWindow = $true
        $info.RedirectStandardInput = $true
        $script:StartupLogger = [System.Diagnostics.Process]::Start($info)
    } catch {
        $script:StartupLogger = $null
    }
}

function Stop-StartupLogging {
    $logger = $script:StartupLogger
    $script:StartupLogger = $null
    if ($null -eq $logger) {
        return
    }
    try {
        $logger.StandardInput.Close()
        if (-not $logger.WaitForExit(5000)) {
            $logger.Kill()
            $logger.WaitForExit()
        }
    } catch {
        # Diagnostic cleanup must not replace the launch failure.
    } finally {
        $logger.Dispose()
    }
}

function Write-StartupOutput($Record) {
    $line = [string]$Record
    Microsoft.PowerShell.Utility\Write-Host $line
    # On a first installation Python appears during setup; begin logging then.
    Start-StartupLogging
    if ($null -ne $script:StartupLogger) {
        try {
            $script:StartupLogger.StandardInput.WriteLine($line)
            $script:StartupLogger.StandardInput.Flush()
        } catch {
            Stop-StartupLogging
        }
    }
}

function Show-StartupHeader {
    Write-Host "============================================================"
    Write-Host "                        ABOOK"
    Write-Host "============================================================"
    Write-Host "Đang khởi động ABook..." -ForegroundColor Cyan
    Write-Host ""
}

function Wait-AppWindow(
    [System.Diagnostics.Process]$Process,
    [string]$ReadyFile
) {
    $startedAt = [DateTime]::UtcNow
    $deadline = $startedAt.AddSeconds($StartupWindowTimeoutSeconds)
    $nextProgress = $startedAt.AddSeconds($StartupProgressIntervalSeconds)

    while ([DateTime]::UtcNow -lt $deadline) {
        if (Test-Path -LiteralPath $ReadyFile -PathType Leaf) {
            return
        }
        if ($Process.HasExited) {
            if ($Process.ExitCode -eq 0) {
                return
            }
            throw "Tiến trình ABook đã kết thúc với exit code $($Process.ExitCode)."
        }
        $Process.Refresh()
        if ($Process.MainWindowHandle -ne [IntPtr]::Zero) {
            return
        }
        $now = [DateTime]::UtcNow
        if ($now -ge $nextProgress) {
            $elapsed = [int]($now - $startedAt).TotalSeconds
            Write-Host "ABook vẫn đang khởi động... ${elapsed}s"
            $nextProgress = $now.AddSeconds($StartupProgressIntervalSeconds)
        }
        Start-Sleep -Milliseconds $StartupPollMilliseconds
    }

    throw "ABook chưa hiển thị cửa sổ sau $StartupWindowTimeoutSeconds giây."
}

function Start-App {
    Write-Host "Đang nạp giao diện..."
    Remove-Item -Force -LiteralPath $StartupReadyFile -ErrorAction SilentlyContinue
    $env:ABOOK_READY_FILE = $StartupReadyFile
    try {
        $arguments = "`"$AppScript`""
        if ($OpenFile) {
            $arguments += " `"$OpenFile`""
        }
        $process = Start-Process -FilePath $Pythonw -ArgumentList $arguments -WorkingDirectory $ProjectRoot -PassThru
        Wait-AppWindow $process $StartupReadyFile
        Write-Host "Cửa sổ ABook đã sẵn sàng." -ForegroundColor Green
    } finally {
        Remove-Item -Force -LiteralPath $StartupReadyFile -ErrorAction SilentlyContinue
        Remove-Item Env:ABOOK_READY_FILE -ErrorAction SilentlyContinue
    }
}

function Install-AppShortcuts {
    try {
        & $ShortcutScript -ProjectRoot $ProjectRoot | Out-Null
    } catch {
        # Shortcut là tiện ích tích hợp Windows; lỗi tạo shortcut không được chặn app khởi động.
    }
}

function Invoke-Launcher {
    Show-StartupHeader
    Install-AppShortcuts
    Write-Host "Đang kiểm tra môi trường..."
    $runtimeReady = Test-AppRuntime

    if (-not $runtimeReady) {
        $canRepairDependencies = (
            (Test-Path -LiteralPath $SetupMarker -PathType Leaf) -and
            (Test-Path -LiteralPath $Python -PathType Leaf) -and
            (Test-Path -LiteralPath $Pythonw -PathType Leaf)
        )
        if ($canRepairDependencies) {
            Write-Host ""
            Write-Host "Môi trường hoặc cache model đã cũ; đang repair runtime đã khóa."
            Write-Host "Dữ liệu project và các checkpoint audiobook được giữ nguyên."
            if ($script:RuntimeCheckDetails) {
                Write-Host "Phát hiện: $script:RuntimeCheckDetails" -ForegroundColor DarkGray
            }
            & $SetupScript -NoPause -DependenciesOnly
            if ($LASTEXITCODE -ne 0) {
                throw "Repair dependency trả về mã lỗi $LASTEXITCODE."
            }
            if (-not (Test-AppRuntime)) {
                throw "Môi trường vẫn chưa sẵn sàng sau repair dependency.`n$script:RuntimeCheckDetails"
            }
        } else {
            Write-Host ""
            Write-Host "Lần chạy đầu hoặc môi trường cần được sửa."
            Write-Host "Chương trình sẽ tự động cài đặt và tải model cần thiết."
            Write-Host "Quá trình này cần Internet và có thể sử dụng nhiều dung lượng SSD."
            Write-Host ""
            & $SetupScript -NoPause
            if ($LASTEXITCODE -ne 0) {
                throw "Trình cài đặt trả về mã lỗi $LASTEXITCODE."
            }
            if (-not (Test-AppRuntime)) {
                throw "Môi trường vẫn chưa sẵn sàng sau khi cài đặt.`n$script:RuntimeCheckDetails"
            }
        }
    }

    Write-Host "[OK] Môi trường sẵn sàng."
    Start-App
}

$script:launcherExitCode = 0
Start-StartupLogging
try {
    & {
        try {
            Invoke-Launcher
        } catch {
            $script:launcherExitCode = 1
            Write-Host ""
            Write-Host "KHÔNG THỂ KHỞI ĐỘNG ABOOK." -ForegroundColor Red
            Write-Host "Không có project audiobook nào bị thay đổi."
            Write-Host "Chi tiết: $($_.Exception.Message)" -ForegroundColor Red
            Write-Host "Log khởi động: $StartupLog" -ForegroundColor Yellow
        }
    } *>&1 | ForEach-Object { Write-StartupOutput $_ }
} finally {
    Stop-StartupLogging
}

if ($launcherExitCode -ne 0) {
    Wait-BeforeClose
    exit $launcherExitCode
}
exit 0
