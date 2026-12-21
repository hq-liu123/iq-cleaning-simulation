$ErrorActionPreference='Stop'
$here=Split-Path -Parent $PSScriptRoot
$project=Split-Path -Parent (Split-Path -Parent $here)
$target=Join-Path $here ('复跑_'+(Get-Date -Format 'yyyyMMdd_HHmmss'))
if (Test-Path -LiteralPath $target){throw '目标目录已经存在'}
$python=Join-Path (Split-Path -Parent $project) '清洗工作台\runtime\python.exe'
if (-not (Test-Path -LiteralPath $python)) {$python=(Get-Command python.exe -ErrorAction Stop).Source}
$restore=@{}
foreach($key in 'PYTHONPATH','IQ4_RUN','PYTHONUTF8','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'){$restore[$key]=[Environment]::GetEnvironmentVariable($key,'Process')}
try {
    $env:IQ4_RUN=$target
    $env:PYTHONUTF8='1'
    $env:OPENBLAS_NUM_THREADS='1'
    $env:MKL_NUM_THREADS='1'
    $env:OMP_NUM_THREADS='1'
    $env:PYTHONPATH=Join-Path $project '仿真实验\循环谱清洗仿真\.venv\Lib\site-packages'
    foreach($i in 1,2,3){
        & $python -B -u (Join-Path $PSScriptRoot '01_生成.py') $i
        if ($LASTEXITCODE -ne 0){throw "第 $i 批生成失败"}
    }
    foreach($file in @('02_无标签清洗.py','03_逐块核验.py','04_对照页.py','05_报告.py')){
        & $python -B -u (Join-Path $PSScriptRoot $file)
        if ($LASTEXITCODE -ne 0){throw "执行失败 $file"}
    }
    Write-Output $target
} finally {
    foreach($key in $restore.Keys){[Environment]::SetEnvironmentVariable($key,$restore[$key],'Process')}
}
