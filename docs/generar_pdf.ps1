<#
    Imprime docs\estado.html a PDF con Edge (headless) y deja una copia junto a los
    resúmenes del resto de proyectos.

    Uso:  powershell -ExecutionPolicy Bypass -File docs\generar_pdf.ps1
#>
$ErrorActionPreference = 'Stop'
$aqui    = $PSScriptRoot
$html    = Join-Path $aqui 'estado.html'
$destino = Join-Path $aqui 'ESTADO_ARQUITECTURA.pdf'
$copia   = 'C:\Users\quile\OneDrive\PROYECTOS\_RESUMENES\pdf\MEGACEREBRO-MCP.pdf'

$edge = @(
  "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
  "C:\Program Files\Microsoft\Edge\Application\msedge.exe",
  "C:\Program Files\Google\Chrome\Application\chrome.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw "No se ha encontrado Edge ni Chrome." }

if (Test-Path $destino) { Remove-Item $destino }
$uri = 'file:///' + (([uri]$html).AbsolutePath)
# Perfil propio: no se engancha al Edge abierto y se puede cerrar sin tocarlo.
$perfil = Join-Path $env:TEMP 'megacerebro_edge_pdf'
$p = Start-Process -FilePath $edge -PassThru -NoNewWindow -ArgumentList @(
  '--headless', '--disable-gpu', '--no-pdf-header-footer', '--no-first-run',
  ('--user-data-dir="{0}"' -f $perfil),
  ('--print-to-pdf="{0}"' -f $destino), ('"{0}"' -f $uri)
)
# Edge headless a veces no termina tras imprimir: se espera al archivo, no al proceso.
$t = 0
while ($t -lt 60 -and -not ((Test-Path $destino) -and (Get-Item $destino).Length -gt 0)) { Start-Sleep -Milliseconds 500; $t += 0.5 }
Start-Sleep -Seconds 1
Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe' OR Name = 'chrome.exe'" |
  Where-Object { $_.CommandLine -like "*megacerebro_edge_pdf*" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
if (-not (Test-Path $destino)) { throw "Edge no genero el PDF." }

if (Test-Path (Split-Path $copia)) { Copy-Item $destino $copia -Force }
Write-Host ("OK  {0}  ({1:N1} KB)" -f $destino, ((Get-Item $destino).Length / 1KB))
