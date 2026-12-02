<#
Teste do pacote num Windows recem-instalado e SEM rede, usando o Windows Sandbox (Windows 10/11 Pro).
So dados sinteticos. O Sandbox e descartavel: ao fechar, tudo que estava nele some.

Requisitos (uma vez, como administrador, e com virtualizacao ligada na BIOS):
  Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All

Uso:
  powershell -ExecutionPolicy Bypass -File scripts\teste_sandbox.ps1 -Pacote dist\SafeAnalytics-0.15.0

O que acontece dentro do Sandbox:
  1. scripts\teste_pacote_limpo.py roda com o Python do proprio pacote (nao ha outro Python la dentro):
     copia para pasta com acentos, jornada completa, rede bloqueada tambem no processo, servidor e interface.
  2. Duplo clique simulado: o SafeAnalytics.exe e aberto e o teste espera o servidor local responder.
  3. O resultado vai para build\sandbox\resultado.txt, que este script mostra ao final.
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

@'
$ErrorActionPreference = "Continue"
$saida = "C:\resultado\resultado.txt"
"Windows: $((Get-CimInstance Win32_OperatingSystem).Caption)" | Out-File $saida -Encoding utf8
"Rede: $(if (Test-Connection 1.1.1.1 -Count 1 -Quiet) { 'LIGADA (o teste devia rodar sem rede)' } else { 'desligada' })" | Out-File $saida -Append -Encoding utf8
& "C:\pacote\runtime\python\python.exe" -B -X utf8 "C:\scripts\teste_pacote_limpo.py" "C:\pacote" 2>&1 | Out-File $saida -Append -Encoding utf8

# Duplo clique: uma copia gravavel do pacote, porque o exe cria o cofre ao lado dele.
Copy-Item "C:\pacote" "C:\Users\WDAGUtilityAccount\Desktop\Pacote" -Recurse -Exclude workspace, exportados
$exe = Get-ChildItem "C:\Users\WDAGUtilityAccount\Desktop\Pacote" -Filter SafeAnalytics.exe -Recurse | Select-Object -First 1
Start-Process $exe.FullName
$ok = $false
foreach ($i in 1..60) {
    Start-Sleep -Seconds 2
    $porta = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalAddress -eq "127.0.0.1" -and (Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).Path -like "*Pacote*python.exe" }
    if ($porta) { $ok = $true; break }
}
"Duplo clique no exe: $(if ($ok) { 'ok, servidor local respondeu' } else { 'FALHOU, o servidor nao subiu em 2 minutos' })" | Out-File $saida -Append -Encoding utf8
"FIM" | Out-File $saida -Append -Encoding utf8
'@ | Out-File (Join-Path $pasta "dentro.ps1") -Encoding utf8

@"
<Configuration>
  <Networking>Disable</Networking>
  <vGPU>Disable</vGPU>
  <MappedFolders>
    <MappedFolder><HostFolder>$pacote</HostFolder><SandboxFolder>C:\pacote</SandboxFolder><ReadOnly>true</ReadOnly></MappedFolder>
    <MappedFolder><HostFolder>$raiz\scripts</HostFolder><SandboxFolder>C:\scripts</SandboxFolder><ReadOnly>true</ReadOnly></MappedFolder>
    <MappedFolder><HostFolder>$pasta</HostFolder><SandboxFolder>C:\resultado</SandboxFolder><ReadOnly>false</ReadOnly></MappedFolder>
  </MappedFolders>
  <LogonCommand><Command>powershell -ExecutionPolicy Bypass -File C:\resultado\dentro.ps1</Command></LogonCommand>
</Configuration>
"@ | Out-File (Join-Path $pasta "teste.wsb") -Encoding utf8

Write-Host "Abrindo o Windows Sandbox sem rede. Nao feche a janela ate o resultado aparecer aqui."
Start-Process $sandbox (Join-Path $pasta "teste.wsb")
$resultado = Join-Path $pasta "resultado.txt"
$limite = (Get-Date).AddMinutes($EsperaMinutos)
while ((Get-Date) -lt $limite) {
    Start-Sleep -Seconds 10
    if ((Test-Path $resultado) -and (Select-String -Path $resultado -Pattern "^FIM" -Quiet)) { break }
}
if (Test-Path $resultado) { Get-Content $resultado } else { Write-Host "Sem resultado em $EsperaMinutos minutos." }
Write-Host "Pode fechar o Sandbox: tudo que estava nele sera descartado."
