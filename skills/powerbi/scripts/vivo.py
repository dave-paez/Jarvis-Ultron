"""Conexión EN VIVO a los reportes abiertos en Power BI Desktop.

Cada reporte abierto tiene su propio motor de datos (msmdsrv.exe) escuchando en un puerto local. Con la
librería de Power BI (Microsoft.PowerBI.AdomdClient.dll, viene con Power BI Desktop) se le pueden hacer
consultas DAX y leer su modelo (tablas, medidas, relaciones). La consulta corre en Windows PowerShell
(que carga la librería .NET); el texto viaja en variables de entorno, nunca pegado en el script, así que
nada de lo que escriba el modelo puede colarse como comando."""
import base64
import json
import os
import subprocess
from pathlib import Path

import psutil

# Varias consultas en UNA sola ejecución de PowerShell: arrancarlo y cargar la librería cuesta 1,5–3 s
# cada vez (leer un modelo son 4 consultas). Cada consulta lleva su propio manejo de error.
SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
function Mensaje($e) { while ($e.InnerException) { $e = $e.InnerException }; $e.Message }
$resultados = New-Object System.Collections.ArrayList
try {
  Add-Type -Path $env:JARVIS_ADOMD
  $con = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$env:JARVIS_PUERTO")
  $con.Open()
} catch {
  @{ error = (Mensaje $_.Exception) } | ConvertTo-Json -Compress; exit
}
foreach ($consulta in @($env:JARVIS_CONSULTAS | ConvertFrom-Json)) {
  try {
    $cmd = $con.CreateCommand()
    $cmd.CommandText = $consulta
    $cmd.CommandTimeout = 120
    $r = $cmd.ExecuteReader()
    $cols = @(for ($i = 0; $i -lt $r.FieldCount; $i++) { $r.GetName($i) })
    $filas = New-Object System.Collections.ArrayList
    $total = 0
    while ($r.Read()) {
      $total++
      if ($filas.Count -lt [int]$env:JARVIS_MAX) {
        $fila = @(for ($i = 0; $i -lt $r.FieldCount; $i++) {
          $v = $r.GetValue($i)
          if ($v -is [DBNull]) { $null } elseif ($v -is [DateTime]) { $v.ToString('yyyy-MM-dd HH:mm') } else { $v }
        })
        [void]$filas.Add($fila)
      }
    }
    $r.Close()
    [void]$resultados.Add(@{ columnas = $cols; filas = $filas; total = $total })
  } catch {
    [void]$resultados.Add(@{ error = (Mensaje $_.Exception) })
  }
}
$con.Close()
ConvertTo-Json -InputObject @($resultados) -Depth 5 -Compress
"""

def _dll():
    """La librería viene dentro de Power BI Desktop (versión de la Tienda o instalador clásico)."""
    clasica = Path(r"C:\Program Files\Microsoft Power BI Desktop\bin")
    for nombre in ("Microsoft.PowerBI.AdomdClient.dll", "Microsoft.AnalysisServices.AdomdClient.dll"):
        if (clasica / nombre).exists():  # instalador clásico: se mira primero, es instantáneo
            return clasica / nombre
    candidatos = []
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "(Get-AppxPackage Microsoft.MicrosoftPowerBIDesktop).InstallLocation"],
                           capture_output=True, text=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
        if r.stdout.strip():
            candidatos.insert(0, Path(r.stdout.strip()) / "bin")
    except (OSError, subprocess.SubprocessError):
        pass
    for carpeta in candidatos:
        for nombre in ("Microsoft.PowerBI.AdomdClient.dll", "Microsoft.AnalysisServices.AdomdClient.dll"):
            if (carpeta / nombre).exists():
                return carpeta / nombre
    raise RuntimeError("no encontré Power BI Desktop instalado (falta su librería de conexión).")

_dll_cache = []

def ruta_dll():
    if not _dll_cache:
        _dll_cache.append(_dll())
    return _dll_cache[0]

def _titulo_ventana(pid):
    """'Tablero Facturas - Power BI Desktop' → 'Tablero Facturas'."""
    import win32gui
    import win32process
    titulos = []

    def ver(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and win32process.GetWindowThreadProcessId(hwnd)[1] == pid:
            t = win32gui.GetWindowText(hwnd)
            if t.strip():
                titulos.append(t)
    win32gui.EnumWindows(ver, None)
    for t in titulos:
        if "Power BI" in t:
            return t.rsplit(" - Power BI", 1)[0].strip()
    return titulos[0] if titulos else "(sin título)"

def abiertos():
    """Reportes abiertos ahora en Power BI Desktop: [{'reporte': nombre, 'puerto': n}]."""
    resultado = []
    for p in psutil.process_iter(["name", "pid"]):
        if (p.info["name"] or "").lower() != "msmdsrv.exe":
            continue
        try:
            puertos = [c.laddr.port for c in p.net_connections(kind="tcp")
                       if c.status == psutil.CONN_LISTEN and c.laddr.ip in ("127.0.0.1", "::1", "0.0.0.0", "::")]
            padre = p.parent()
            nombre = _titulo_ventana(padre.pid) if padre and "pbidesktop" in padre.name().lower() else "(desconocido)"
        except (psutil.Error, OSError):
            continue
        if puertos:
            resultado.append({"reporte": nombre, "puerto": min(puertos)})
    return resultado

def _ordenar(datos):
    """ConvertTo-Json aplana las listas de un solo elemento: se devuelven a su forma de tabla."""
    if "error" in datos:
        return datos
    if isinstance(datos.get("columnas"), str):
        datos["columnas"] = [datos["columnas"]]
    filas = datos.get("filas") or []
    if filas and not isinstance(filas[0], list):
        filas = [filas] if len(datos["columnas"]) > 1 else [[v] for v in filas]
    datos["filas"] = filas
    return datos

def consultar_varias(puerto, consultas, max_filas=50):
    """Corre varias consultas (DAX o vistas $SYSTEM) en UNA sola ejecución de PowerShell.
    Devuelve un resultado por consulta: {columnas, filas, total} o {error}."""
    entorno = dict(os.environ, JARVIS_ADOMD=str(ruta_dll()), JARVIS_PUERTO=str(puerto),
                   JARVIS_CONSULTAS=json.dumps(list(consultas)), JARVIS_MAX=str(max_filas))
    codificado = base64.b64encode(SCRIPT.encode("utf-16-le")).decode()
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", codificado],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240,
                       env=entorno, creationflags=subprocess.CREATE_NO_WINDOW)
    salida = (r.stdout or "").strip()
    if not salida:
        raise RuntimeError(f"Power BI no respondió. {(r.stderr or '').strip()[:300]}")
    datos = json.loads(salida.splitlines()[-1])
    if isinstance(datos, dict):  # no pudo ni conectarse
        raise RuntimeError(datos.get("error", "Power BI no respondió."))
    return [_ordenar(d) for d in datos]

def consultar(puerto, consulta, max_filas=50):
    """Corre una consulta DAX (EVALUATE …) o una vista del sistema ($SYSTEM.…) en el reporte abierto."""
    datos = consultar_varias(puerto, [consulta], max_filas)[0]
    if "error" in datos:
        raise RuntimeError(datos["error"])
    return datos

def modelo(puerto):
    """Tablas, columnas, medidas (con su DAX y si tienen error) y relaciones del reporte abierto."""
    resultados = consultar_varias(puerto, [
        "SELECT [ID],[Name],[IsHidden] FROM $SYSTEM.TMSCHEMA_TABLES",
        "SELECT [ID],[TableID],[ExplicitName],[Type] FROM $SYSTEM.TMSCHEMA_COLUMNS",
        "SELECT [TableID],[Name],[Expression],[FormatString],[State],[ErrorMessage],[DisplayFolder] "
        "FROM $SYSTEM.TMSCHEMA_MEASURES",
        "SELECT [FromColumnID],[ToColumnID],[IsActive] FROM $SYSTEM.TMSCHEMA_RELATIONSHIPS"], max_filas=5000)
    if errores := [r["error"] for r in resultados if "error" in r]:
        raise RuntimeError(errores[0])
    t_tablas, t_columnas, t_medidas, t_relaciones = (r["filas"] for r in resultados)
    tablas = {t[0]: {"nombre": t[1], "oculta": bool(t[2]), "columnas": [], "medidas": []} for t in t_tablas}
    columnas = {}
    for cid, tid, nombre, tipo in t_columnas:
        columnas[cid] = (tid, nombre)
        if tipo != 3 and tid in tablas:  # 3 = columna interna RowNumber
            tablas[tid]["columnas"].append(nombre)
    for tid, nombre, expr, formato, estado, error, carpeta in t_medidas:
        if tid in tablas:
            tablas[tid]["medidas"].append({"nombre": nombre, "dax": (expr or "").strip(), "formato": formato or "",
                                           "carpeta": carpeta or "", "error": error if estado not in (1, None) else ""})
    relaciones = []
    for desde, hacia, activa in t_relaciones:
        if desde in columnas and hacia in columnas:
            (t1, c1), (t2, c2) = columnas[desde], columnas[hacia]
            relaciones.append({"desde": f"{tablas.get(t1, {}).get('nombre', '?')}[{c1}]",
                               "hacia": f"{tablas.get(t2, {}).get('nombre', '?')}[{c2}]", "activa": bool(activa)})
    return {"tablas": list(tablas.values()), "relaciones": relaciones}
