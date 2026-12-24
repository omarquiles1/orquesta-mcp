"""Registro de gasto y tope diario (idea de ECC cost-tracking / cost-aware-llm-pipeline). Sin red."""

import json
from datetime import date

from test_ask_model import completion

from megacerebro_mcp import server
from megacerebro_mcp.gasto import Gasto


async def test_ask_model_anota_tokens_y_coste_estimado(app, llm):
    llm.responses = [(200, completion("hola"))]
    out = await server.ask_model("deepseek", "di hola")
    assert "coste ≈" in out
    filas = app.gasto.filas()
    assert len(filas) == 1
    f = filas[0]
    assert (f["herramienta"], f["proveedor"], f["modelo"], f["entrada"], f["salida"]) == \
        ("ask_model", "deepseek", "deepseek-v4-pro", 12, 3)
    precio = app.cfg.providers["deepseek"].pricing["deepseek-v4-pro"]
    assert abs(f["coste_usd"] - (12 * precio.input + 3 * precio.output) / 1e6) < 1e-9


async def test_variant_response_model_uses_requested_model_price(app, llm):
    actual = "deepseek-v4-pro-2026-12-01"
    requested = "deepseek-v4-pro"
    precio = app.cfg.providers["deepseek"].pricing[requested]
    coste_esperado = round((12 * precio.input + 3 * precio.output) / 1_000_000, 9)
    llm.responses = [(200, completion("hola", model=actual))]

    out = await server.ask_model("deepseek", "di hola")
    app.cfg.defaults.presupuesto_diario_usd = coste_esperado

    fila = app.gasto.filas()[0]
    assert "proveedor informó" in out and "tarifa: deepseek-v4-pro" in out
    assert fila["modelo"] == actual and fila["modelo_solicitado"] == requested
    assert fila["modelo_tarifa"] == requested
    assert fila["coste_usd"] == coste_esperado
    assert (await server.ask_model("deepseek", "otra")).startswith("ERROR: Presupuesto diario agotado")
    assert len(llm.requests) == 1


async def test_tope_diario_corta_antes_de_llamar(app, llm):
    app.cfg.defaults.presupuesto_diario_usd = 0.5
    app.gasto.anotar("ask_model", "deepseek", "deepseek-v4-pro", 1, 1, 0.6)
    out = await server.ask_model("deepseek", "x")
    assert out.startswith("ERROR: Presupuesto diario agotado") and "presupuesto_diario_usd" in out
    assert llm.requests == []                                    # no se pagó nada
    assert "0.6000/0.50 USD" in await server.list_providers()


async def test_tope_rechaza_registros_sin_coste_estimado(app, llm):
    app.cfg.defaults.presupuesto_diario_usd = 1.0
    app.gasto.anotar("ask_model", "custom", "unpriced", 1, 1, None)

    out = await server.ask_model("deepseek", "x")

    assert out.startswith("ERROR: Hay 1 llamada(s) de hoy sin coste estimado")
    assert llm.requests == []


async def test_tope_rechaza_modelo_solicitado_sin_tarifa(app, llm):
    app.cfg.defaults.presupuesto_diario_usd = 1.0

    out = await server.ask_model("deepseek", "x", model="unpriced-model")

    assert out.startswith("ERROR: No hay precio configurado para deepseek/unpriced-model")
    assert llm.requests == []


async def test_sin_tope_por_defecto(app, llm):
    assert app.cfg.defaults.presupuesto_diario_usd is None
    llm.responses = [(200, completion("ok"))]
    app.gasto.anotar("ask_model", "deepseek", "deepseek-v4-pro", 1, 1, 999.0)
    assert (await server.ask_model("deepseek", "x")).startswith("ok")


async def test_herramienta_consumo_resume_por_modelo(app, llm):
    assert "Sin llamadas de pago" in await server.consumo()
    llm.responses = [(200, completion("a")), (200, completion("b", model="gpt-6.1-sol"))]
    await server.ask_model("deepseek", "x")
    await server.ask_model("openai", "x")
    app.gasto.anotar("ask_model", "openai", "modelo-raro", 5, 5, None)
    out = await server.consumo(7)
    assert "3 llamadas" in out and "deepseek/deepseek-v4-pro" in out and "openai/gpt-6.1-sol" in out
    assert "1 sin precio" in out


def test_gasto_ignora_lineas_rotas_y_filtra_por_dias(tmp_path):
    g = Gasto(tmp_path / "gasto.jsonl")
    (tmp_path / "gasto.jsonl").write_text(
        json.dumps({"fecha": "2026-11-01T10:00:00", "coste_usd": 1.0}) + "\n{roto\n"
        + json.dumps({"fecha": "2026-11-15T10:00:00", "coste_usd": 0.25}) + "\n", encoding="utf-8")
    hoy = date(2026, 11, 15)
    assert len(g.filas(None, hoy)) == 2 and len(g.filas(1, hoy)) == 1
    assert g.hoy_usd(hoy) == 0.25
    g.comprobar(None, hoy)
    g.comprobar(0.3, hoy)


async def test_reservas_impiden_superar_el_tope_con_llamadas_simultaneas(app, llm):
    import asyncio

    from megacerebro_mcp.server import _peor_caso
    precio = app.cfg.providers["deepseek"].pricing["deepseek-v4-pro"]
    una = _peor_caso(0, app.cfg.defaults.max_tokens, precio)
    app.cfg.defaults.presupuesto_diario_usd = una * 1.5      # cabe una reserva, no dos
    llm.responses = [(200, completion("ok"))]

    a, b = await asyncio.gather(server.ask_model("deepseek", "x"), server.ask_model("deepseek", "x"))

    assert a.startswith("ok") and b.startswith("ERROR: Presupuesto diario agotado")
    assert len(llm.requests) == 1
    assert app.gasto._reservas == {}                          # la reserva se libera al terminar
    assert (await server.ask_model("deepseek", "x")).startswith("ok")   # el gasto real era pequeño


async def test_reserva_se_libera_si_la_llamada_falla(app, llm):
    app.cfg.defaults.presupuesto_diario_usd = 1.0
    llm.responses = [(401, {"error": {"message": "bad key"}})]
    assert (await server.ask_model("deepseek", "x")).startswith("ERROR: 401")
    assert app.gasto._reservas == {}


async def test_un_prompt_enorme_no_cabe_en_el_tope(app, llm):
    app.cfg.defaults.presupuesto_diario_usd = 0.05
    out = await server.ask_model("deepseek", "x" * 200_000)
    assert out.startswith("ERROR: Presupuesto diario agotado") and llm.requests == []
