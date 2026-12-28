# Start from an existing installation. This launcher never installs or downloads anything.
[CmdletBinding()]
param(
    [ValidateSet('scifact','fixture')][string] $Dataset = 'scifact',
    [ValidateRange(1024,65535)][int] $Port = 18765,
    [ValidateSet('qwen2.5:1.5b','llama3.2:1b')][string] $ReviewModel,
    [switch] $Check
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root 'artifacts\app\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    $Python = (Get-Command python -CommandType Application | Select-Object -First 1).Source
}
$Settings = @{
    PYTHONPATH = (Join-Path $Root 'src')
    HF_HOME = (Join-Path $Root 'artifacts\hf')
    HF_HUB_OFFLINE = '1'
    TRANSFORMERS_OFFLINE = '1'
    TOKENIZERS_PARALLELISM = 'false'
    OPENBLAS_NUM_THREADS = '1'
    OMP_NUM_THREADS = '4'
    MKL_NUM_THREADS = '4'
    PYTHONUTF8 = '1'
}
$Previous = @{}
Push-Location -LiteralPath $Root
try {
    foreach ($Name in $Settings.Keys) {
        $Previous[$Name] = [Environment]::GetEnvironmentVariable($Name, 'Process')
        [Environment]::SetEnvironmentVariable($Name, $Settings[$Name], 'Process')
    }
    if ($Check) {
        $Pattern = if ($Dataset -eq 'fixture') { 'test_api.py' } else { 'full_demo.py' }
        & $Python -m unittest discover -s tests/research -p $Pattern -v
    } else {
        $Options = @('--dataset', $Dataset, '--port', $Port)
        if ($ReviewModel) {
            $Options += @('--review-model', $ReviewModel)
        }
        & $Python -m evidencerag.api @Options
    }
    if ($LASTEXITCODE -ne 0) {
        throw 'EvidenceRAG stopped. Check the setup instructions in docs/RESEARCH_SETUP.md and the selected port.'
    }
} finally {
    foreach ($Name in $Previous.Keys) {
        [Environment]::SetEnvironmentVariable($Name, $Previous[$Name], 'Process')
    }
    Pop-Location
}
