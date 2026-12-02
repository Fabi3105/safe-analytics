<#
Teste do pacote num Windows recem-instalado e SEM rede, usando o Windows Sandbox (Windows 10/11 Pro).
So dados sinteticos. O Sandbox e descartavel: ao fechar, tudo que estava nele some.

Requisitos (uma vez, como administrador, e com virtualizacao ligada; reinicie depois):
  Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All

Uso:
  powershell -ExecutionPolicy Bypass -File scripts\teste_sandbox.ps1 -Pacote dist\SafeAnalytics-0.15.1

O que acontece dentro do Sandbox:
  1. scripts\teste_pacote_limpo.py roda com o Python do proprio pacote (nao ha outro Python la dentro):
     copia para pasta com acentos, jornada completa, rede bloqueada tambem no processo, servidor e interface.
  2. Duplo clique simulado: o SafeAnalytics.exe e aberto e o teste espera o servidor local responder.
  3. O resultado vai para build\sandbox\resultado.txt, que este script mostra ao final.

No Windows 10 o Sandbox nao aceita <SandboxFolder> (erro 0x80070057): cada pasta compartilhada aparece
na Area de Trabalho da maquina descartavel, com o nome da pasta original.
#>
param([Parameter(Mandatory = $true)][string]$Pacote, [int]$EsperaMinutos = 20)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$pacote = (Resolve-Path $Pacote).Path
$sandbox = "$env:windir\System32\WindowsSandbox.exe"
if (-not (Test-Path $sandbox)) {
    Write-Host "Windows Sandbox nao esta instalado. Veja os requisitos no inicio deste arquivo."
    exit 2
}
$pasta = Join-Path $raiz "build\sandbox"
New-Item -ItemType Directory -Force $pasta | Out-Null
Remove-Item (Join-Path $pasta "resultado.txt") -ErrorAction SilentlyContinue
$utf8 = New-Object Text.UTF8Encoding $false

$dentro = @'
$ErrorActionPreference = "Continue"
$mesa = "C:\Users\WDAGUtilityAccount\Desktop"
$pacote = Join-Path $mesa "__PACOTE__"
$saida = Join-Path $mesa "sandbox\resultado.txt"
"Windows: $((Get-CimInstance Win32_OperatingSystem).Caption)" | Out-File $saida -Encoding utf8
"Rede: $(if (Test-Connection 1.1.1.1 -Count 1 -Quiet) { 'LIGADA (o teste devia rodar sem rede)' } else { 'desligada' })" | Out-File $saida -Append -Encoding utf8
& (Join-Path $pacote "runtime\python\python.exe") -B -X utf8 (Join-Path $mesa "scripts\teste_pacote_limpo.py") $pacote 2>&1 | Out-File $saida -Append -Encoding utf8

# Duplo clique: uma copia gravavel do pacote, porque o exe cria o cofre ao lado dele.
$copia = Join-Path $mesa "Pacote"
Copy-Item $pacote $copia -Recurse
$exe = Get-ChildItem $copia -Filter SafeAnalytics.exe | Select-Object -First 1
Start-Process $exe.FullName
$ok = $false
foreach ($i in 1..60) {
    Start-Sleep -Seconds 2
    # O exe usa pythonw.exe (sem janela de console).
    $porta = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalAddress -eq "127.0.0.1" -and (Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).Path -like "*\Pacote\*pythonw.exe" }
    if ($porta) {
        try { $resposta = Invoke-WebRequest "http://127.0.0.1:$($porta[0].LocalPort)/" -UseBasicParsing -TimeoutSec 20; $ok = $resposta.StatusCode -lt 500 } catch { $ok = $_.Exception.Response -ne $null }
        if ($ok) { break }
    }
}
"Duplo clique no exe: $(if ($ok) { 'ok, servidor local respondeu' } else { 'FALHOU, o servidor nao subiu em 2 minutos' })" | Out-File $saida -Append -Encoding utf8
if (-not $ok) {
    # Diagnostico sem dados: processos do pacote e titulos de janelas abertas (mensagens de erro do launcher).
    Get-Process | Where-Object { $_.Path -like "*\Pacote\*" } | ForEach-Object { "  processo: " + $_.ProcessName } | Out-File $saida -Append -Encoding utf8
    Get-Process | Where-Object { $_.MainWindowTitle } | ForEach-Object { "  janela: " + $_.ProcessName + " - " + $_.MainWindowTitle } | Out-File $saida -Append -Encoding utf8
}
"FIM" | Out-File $saida -Append -Encoding utf8
'@
$dentro = $dentro.Replace("__PACOTE__", (Split-Path $pacote -Leaf))
[IO.File]::WriteAllText((Join-Path $pasta "dentro.ps1"), $dentro, $utf8)

$wsb = @"
<Configuration>
  <Networking>Disable</Networking>
  <vGPU>Disable</vGPU>
  <MappedFolders>
    <MappedFolder><HostFolder>$pacote</HostFolder><ReadOnly>true</ReadOnly></MappedFolder>
    <MappedFolder><HostFolder>$raiz\scripts</HostFolder><ReadOnly>true</ReadOnly></MappedFolder>
    <MappedFolder><HostFolder>$pasta</HostFolder><ReadOnly>false</ReadOnly></MappedFolder>
  </MappedFolders>
  <LogonCommand><Command>powershell -ExecutionPolicy Bypass -File C:\Users\WDAGUtilityAccount\Desktop\sandbox\dentro.ps1</Command></LogonCommand>
</Configuration>
"@
[IO.File]::WriteAllText((Join-Path $pasta "teste.wsb"), $wsb, $utf8)

Write-Host "Abrindo o Windows Sandbox sem rede. Nao feche a janela ate o resultado aparecer aqui."
# Entre aspas: com espacos no caminho ("Projeto de Analise"), o Sandbox recebe pedacos e falha com 0x80070057.
Start-Process $sandbox ('"' + (Join-Path $pasta "teste.wsb") + '"')
$resultado = Join-Path $pasta "resultado.txt"
$limite = (Get-Date).AddMinutes($EsperaMinutos)
while ((Get-Date) -lt $limite) {
    Start-Sleep -Seconds 10
    if ((Test-Path $resultado) -and (Select-String -Path $resultado -Pattern "^FIM" -Quiet)) { break }
}
if (Test-Path $resultado) { Get-Content $resultado } else { Write-Host "Sem resultado em $EsperaMinutos minutos." }
Write-Host "Pode fechar o Sandbox: tudo que estava nele sera descartado."
