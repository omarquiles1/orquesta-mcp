"""Registro de gasto en otros modelos y tope diario (15/11/2026).

Idea tomada de ECC (github.com/affaan-m/ECC, MIT): `cost-tracking` y `cost-aware-llm-pipeline`
(«presupuesto con tracker inmutable, cortar antes de pasarse»).

* Una línea por llamada en ``outputs/gasto.jsonl`` (outputs/ no va a git: es por equipo).
* ``defaults.presupuesto_diario_usd`` en providers.yaml: si lo gastado hoy llega al tope, las
  herramientas de pago devuelven ERROR antes de llamar al proveedor. Sin tope por defecto.
* El coste se calcula con la tabla ``pricing`` de providers.yaml: es una estimación (los precios
  cambian); si un modelo no tiene precio se registra sin coste y se dice.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .retry import ToolError

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Gasto:
    ruta: Path

    def anotar(self, herramienta: str, proveedor: str, modelo: str, entrada: int | None, salida: int | None,
               coste_usd: float | None, latencia_s: float | None = None) -> None:
        fila = {"fecha": datetime.now().isoformat(timespec="seconds"), "herramienta": herramienta,
                "proveedor": proveedor, "modelo": modelo, "entrada": entrada, "salida": salida,
                "coste_usd": None if coste_usd is None else round(coste_usd, 9),
                "latencia_s": None if latencia_s is None else round(latencia_s, 2)}
        try:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            with self.ruta.open("a", encoding="utf-8") as f:
                f.write(json.dumps(fila, ensure_ascii=False) + "\n")
        except OSError as e:          # el registro nunca tumba una respuesta ya pagada
            log.warning("No se pudo anotar el gasto: %s", e)

    def filas(self, dias: int | None = None, hoy: date | None = None) -> list[dict]:
        if not self.ruta.is_file():
            return []
        desde = ((hoy or date.today()) - timedelta(days=dias - 1)).isoformat() if dias else ""
        salida = []
        for linea in self.ruta.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                f = json.loads(linea)
            except ValueError:
                continue
            if isinstance(f, dict) and str(f.get("fecha", "")) >= desde:
                salida.append(f)
        return salida

    def hoy_usd(self, hoy: date | None = None) -> float:
        return sum(f.get("coste_usd") or 0 for f in self.filas(1, hoy))

    def comprobar(self, tope_usd: float | None, hoy: date | None = None) -> None:
        """Lanza ToolError si el gasto de hoy ya llegó al tope (None = sin tope)."""
        if tope_usd is None:
            return
        gastado = self.hoy_usd(hoy)
        if gastado >= tope_usd:
            raise ToolError(f"Presupuesto diario agotado: {gastado:.4f} de {tope_usd:.2f} USD hoy. Resuélvelo "
                            "sin otro modelo, espera a mañana o sube defaults.presupuesto_diario_usd en "
                            "config/providers.yaml.")

    def resumen(self, dias: int = 30, tope_usd: float | None = None, hoy: date | None = None) -> str:
        filas = self.filas(dias, hoy)
        hoy_s = (hoy or date.today()).isoformat()
        de_hoy = sum(f.get("coste_usd") or 0 for f in filas if str(f.get("fecha", "")).startswith(hoy_s))
        tope = "sin tope" if tope_usd is None else f"tope {tope_usd:.2f} USD"
        if not filas:
            return f"Sin llamadas de pago en los últimos {dias} días (hoy 0 USD, {tope})."
        grupos: dict[str, dict] = {}
        for f in filas:
            g = grupos.setdefault(f"{f.get('proveedor')}/{f.get('modelo')}",
                                  {"llamadas": 0, "entrada": 0, "salida": 0, "coste": 0.0, "sin_precio": 0})
            g["llamadas"] += 1
            g["entrada"] += f.get("entrada") or 0
            g["salida"] += f.get("salida") or 0
            g["coste"] += f.get("coste_usd") or 0
            g["sin_precio"] += f.get("coste_usd") is None
        total = sum(g["coste"] for g in grupos.values())
        lineas = [f"Gasto en otros modelos, últimos {dias} días: {total:.4f} USD en {len(filas)} llamadas · "
                  f"hoy {de_hoy:.4f} USD ({tope}). Coste estimado con la tabla pricing de providers.yaml."]
        for k, g in sorted(grupos.items(), key=lambda kv: -kv[1]["coste"]):
            aviso = f" · {g['sin_precio']} sin precio" if g["sin_precio"] else ""
            lineas.append(f"- {k}: {g['llamadas']} llamadas · {g['entrada']} entrada / {g['salida']} salida · "
                          f"{g['coste']:.4f} USD{aviso}")
        return "\n".join(lineas)
