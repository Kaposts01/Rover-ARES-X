"""R24 (comentarios del evaluador): temperatura interna en el difuso, causa final, récords con versión del puntaje, motivo de la
recarga, textos sin códigos internos e `info.titulo` de la comparación. Solo TestClient; sin servidor ni navegador."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi.testclient import TestClient  # noqa: E402

from api import records  # noqa: E402
from api.servidor import crear_app  # noqa: E402
from juego import puntaje  # noqa: E402

CODIGO_INTERNO = re.compile(r"(?<![A-Za-z0-9_])[A-Z]{1,5}-[A-Z0-9]+(?:-[A-Z0-9]+)*(?![A-Za-z0-9_])")


def _cliente(planeta="Mercurio", nivel=1, semilla=3, modo="rover"):
    app = crear_app()
    c = TestClient(app)
    r = c.post("/partida", json={"semilla": semilla, "nivel": nivel, "tamano": "pequeno", "planeta": planeta, "modo": modo})
    assert r.status_code == 200, r.text
    c.post("/modo", json={"modo": "automatico"})
    return c, app.state.sesion


# ---------- A: la temperatura interna llega al difuso y se publica ----------
def test_ia_paso_publica_la_temperatura_interna_que_recibio_el_difuso():
    c, s = _cliente("Mercurio")
    comprobados, maxima = 0, 0.0
    for _ in range(40):
        antes = s.partida.t_int                      # la T_int con que el difuso decide este paso
        c.post("/paso")
        d = c.get("/ia/paso").json()
        if d.get("difuso") and d["paso_ia"] == s.partida.mision.paso:      # paso de marcha (no pausa): el difuso decidió
            assert d["difuso"]["entradas"]["temperatura"] == pytest.approx(antes, abs=1e-6)
            maxima = max(maxima, d["difuso"]["entradas"]["temperatura"])
            comprobados += 1
    assert comprobados > 10 and maxima > 40.0        # antes: siempre 0


def test_estado_publica_pausas_y_pasos_sobre_tolerancia_en_mercurio():
    c, s = _cliente("Mercurio")
    for _ in range(60):
        c.post("/paso")
    e = c.get("/estado").json()
    assert e["pausas_enfriamiento"] > 0 and e["pasos_sobre_tolerancia"] == 0
    assert e["temperatura_interna"] <= e["tolerancia"]
    detalle = [c.get("/ia/paso").json()["supervisor"].get("detalle") for _ in range(1)][0]
    assert detalle is None or "enfriamiento" in detalle or "recarga" in detalle.lower()


def test_ia_paso_explica_la_pausa_de_enfriamiento():
    c, s = _cliente("Venus")
    s.partida.termico.t_int = 57.0
    c.post("/paso")
    d = c.get("/ia/paso").json()
    assert d["supervisor"]["accion"] == "enfriar"
    assert "Parada de enfriamiento" in d["supervisor"]["detalle"] and "T-ENFRIAR" not in d["supervisor"]["detalle"]


# ---------- cumplida_con_dano y causa_final ----------
def test_cumplida_con_dano_avisa_sin_cambiar_la_victoria():
    c, s = _cliente("Marte")
    p = s.partida
    p.mision.estado = "EXITO"
    assert c.get("/estado").json()["cumplida_con_dano"] is None
    p.termico.pasos_sobre_total = 53
    e = c.get("/estado").json()
    assert e["estado"] == "EXITO" and e["causa_final"] is None
    assert e["cumplida_con_dano"]["pasos_sobre_tolerancia"] == 53
    assert "53 pasos sobre la tolerancia" in e["cumplida_con_dano"]["texto"] and "1060 puntos" in e["cumplida_con_dano"]["texto"]


def test_causa_final_bateria_agotada_con_paso_y_distancia_a_la_base():
    c, s = _cliente("Marte", nivel=2)
    p = s.partida
    for _ in range(12):
        c.post("/paso")
    p.rover.bateria = 0.0
    p.mision.estado = "FRACASO"
    cf = c.get("/estado").json()["causa_final"]
    assert cf["codigo"] == "BATERIA_AGOTADA"
    assert re.fullmatch(r"Se agotó la batería en el paso \d+, (a \d+ celdas? de la base más cercana|en una base de recarga)", cf["texto"])


def test_causa_final_sin_ruta_modo_seguro_barranco_y_exito():
    c, s = _cliente("Marte")
    p = s.partida
    assert c.get("/estado").json()["causa_final"] is None            # en curso
    p.mision.estado = "SIN_RUTA"
    cf = c.get("/estado").json()["causa_final"]
    assert cf["codigo"] == "SIN_RUTA" and cf["texto"].startswith("Sin ruta posible hacia")
    p.mision.estado = "MODO_SEGURO"
    p.mision.log.registrar(paso=9, estado="MODO_SEGURO", posicion="(1, 1)", bateria=50.0, accion="modo_seguro", velocidad=0.0,
                           p_barranco=None, p_obstaculo=None, reglas="", motivos="V-SENSOR-NAN")
    cf = c.get("/estado").json()["causa_final"]
    assert cf["codigo"] == "MODO_SEGURO" and "un sensor falló" in cf["texto"] and "V-SENSOR" not in cf["texto"]
    from simulador import BARRANCO
    p.mision.estado = "FRACASO"
    p.mundo.tipo[tuple(p.rover.posicion)] = BARRANCO
    cf = c.get("/estado").json()["causa_final"]
    f, col = p.rover.posicion
    assert cf == {"codigo": "CAIDA_BARRANCO", "texto": f"Cayó a un barranco en fila {f}, columna {col}"}
    p.mision.estado = "EXITO"
    assert c.get("/estado").json()["causa_final"] is None


def test_causa_final_usa_el_aviso_de_fracaso_y_cae_a_un_texto_generico():
    c, s = _cliente("Marte")
    p = s.partida
    p.mision.estado = "FRACASO"
    assert c.get("/estado").json()["causa_final"]["codigo"] == "FRACASO"
    p._avisar("Batería insuficiente para llegar a los sitios científicos restantes")
    cf = c.get("/estado").json()["causa_final"]
    assert cf == {"codigo": "BATERIA_INSUFICIENTE", "texto": "Batería insuficiente para llegar a los sitios científicos restantes"}


def test_fichas_de_comparar_traen_causa_final_y_dano():
    c = TestClient(crear_app())
    r = c.post("/comparar", json={"semilla": 3, "nivel": 1, "tamano": "pequeno", "politica_a": "hibrido", "politica_b": "sin_rna"})
    ident = r.json()["id"]
    ult = c.post(f"/comparar/{ident}/avanzar", json={"pasos": 5}).json()["lados"][0]["pasos"][-1]
    assert {"causa_final", "cumplida_con_dano", "pasos_sobre_tolerancia"} <= set(ult)
    assert ult["causa_final"] is None


def test_reporte_incluye_la_causa_y_no_muestra_codigos_internos():
    from api.reporte import construir_html
    c, s = _cliente("Mercurio")
    for _ in range(40):
        c.post("/paso")
    p = s.partida
    p.rover.bateria = 0.0
    p.mision.estado = "FRACASO"
    t = c.get("/reporte.html").text
    assert "Causa del fracaso" in t and "Se agotó la batería en el paso" in t
    assert "Pasos sobre la tolerancia térmica" in t
    visibles = re.sub(r"<style>.*?</style>", "", t, flags=re.S)
    visibles = re.sub(r"<[^>]+>", " ", visibles)
    visibles = visibles.replace("ARES-X", "ARES")         # el nombre del juego no es un código
    assert not CODIGO_INTERNO.findall(visibles), CODIGO_INTERNO.findall(visibles)
    # un motivo sin traducción se humaniza, no se muestra tal cual
    html = construir_html({"estado": {}, "filas_log": [], "historial": [{"n": 1, "paso_mision": 1, "modo": "automatico", "accion": "enfriar",
                                                                          "tecnica": "supervisor", "motivo": "T-ENFRIAR;CODIGO-NUEVO"}]})
    assert "CODIGO-NUEVO" not in html and "codigo nuevo" in html and "T-ENFRIAR" not in html


def test_narrador_no_deja_codigos_ni_claves_sin_tilde():
    from api.narrador import narrar_fila
    t = narrar_fila({"paso": 3, "accion": "enfriar", "velocidad": 0.0, "reglas": "R10", "motivos": "T-ENFRIAR"})
    assert "se detuvo a enfriar" in t and "T-ENFRIAR" not in t and not CODIGO_INTERNO.findall(t)
    from difuso import REGLAS, FuzzyController
    textos = [r["texto"] for r in FuzzyController().como_dict()["reglas"]]
    assert all("inclinacion" not in x and "bateria" not in x for x in textos)
    assert any("inclinación es fuerte" in x for x in textos) and any("batería es crítica" in x for x in textos)


# ---------- B3: récords con versión del puntaje ----------
@pytest.fixture()
def datos(tmp_path, monkeypatch):
    monkeypatch.setenv("ARES_DATOS_DIR", str(tmp_path / "datos"))
    return tmp_path / "datos"


def _guardar_viejo(datos, **extra):
    base = {"semilla": 5, "planeta": "Marte", "nivel": 2, "tamano": "pequeno", "vehiculo": "rover", "origen": "ia", "resultado": "EXITO",
            "pasos": 90, "puntaje": 1027, "bateria_pct": 50.0, "id": "viejo", "fecha": "2026-11-01T10:00:00"}
    datos.mkdir(parents=True, exist_ok=True)
    (datos / "records.json").write_text(json.dumps({"version": 1, "records": [{**base, **extra}]}), encoding="utf-8")


def test_el_record_antiguo_sin_version_sale_aparte_y_no_se_borra(datos):
    _guardar_viejo(datos)
    c = TestClient(crear_app())
    c.post("/partida", json={"semilla": 5, "nivel": 2, "tamano": "pequeno", "planeta": "Marte"})
    c.post("/modo", json={"modo": "automatico"})
    for _ in range(400):
        if c.post("/paso").json().get("estado") in ("EXITO", "FRACASO", "SIN_RUTA", "MODO_SEGURO"):
            break
    r = c.post("/records/registrar").json()
    assert r["record"]["version_puntaje"] == puntaje.VERSION_PUNTAJE
    if r["record"]["resultado"] == "EXITO":
        assert r["nuevo_record"] is True and r["mejor_anterior"] is None and r["puesto"] == 1      # el de 1027 no cuenta
    d = c.get("/records").json()
    assert [x["id"] for x in d["anteriores"]] == ["viejo"] and d["total_anteriores"] == 1
    assert all(x["version_puntaje"] == puntaje.VERSION_PUNTAJE for x in d["records"] + d["mejores"])
    assert "viejo" not in [x["id"] for x in d["records"]] and d["version_puntaje"] == puntaje.VERSION_PUNTAJE
    d2 = c.get("/records?incluir_anteriores=1").json()
    assert "viejo" in [x["id"] for x in d2["records"]]
    assert next(x for x in d2["records"] if x["id"] == "viejo")["version_puntaje"] == 1
    assert len(records.cargar()) == 2                       # nada se borró del archivo


def test_record_con_version_distinta_tambien_es_anterior(datos):
    _guardar_viejo(datos, version_puntaje=puntaje.VERSION_PUNTAJE - 1)
    assert records.consultar({})["anteriores"][0]["id"] == "viejo"
    _guardar_viejo(datos, version_puntaje=puntaje.VERSION_PUNTAJE)
    d = records.consultar({})
    assert d["anteriores"] == [] and d["records"][0]["id"] == "viejo"


# ---------- B4: por qué se recarga ----------
def test_recarga_dice_por_que_con_numeros():
    c, s = _cliente("Venus", nivel=2, semilla=4)
    visto = None
    for _ in range(260):
        r = c.post("/paso")
        if r.status_code != 200:
            break
        p = s.partida
        if p.motivo_recarga and visto is None:
            visto = dict(p.motivo_recarga)
            d = c.get("/ia/paso").json()
            assert any("Recarga planificada" in a for a in p.avisos)
            break
        if p.estado in ("EXITO", "FRACASO", "SIN_RUTA", "MODO_SEGURO"):
            break
    assert visto is not None, "la partida de Venus nivel 2 semilla 4 recarga"
    assert visto["necesario_pct"] > visto["bateria_pct"] and visto["celdas_restantes"] > 0
    assert re.fullmatch(r"Recarga planificada: quedan \d+ % de batería, y lo que falta de la misión \(unas \d+ celdas, con el margen "
                        r"de desvío\) pide \d+ %", visto["texto"])


# ---------- B6: la comparación siempre trae info.titulo y ningún texto dice «20 semillas» con 100 ----------
def test_comparacion_trae_info_con_titulo_en_todos_los_escenarios():
    from juego.comparacion import ESCENARIOS, INFO_ESCENARIOS
    assert set(INFO_ESCENARIOS) >= set(ESCENARIOS)
    for k in ESCENARIOS:
        i = INFO_ESCENARIOS[k]
        assert i["titulo"] and "_" not in i["titulo"] and k not in i["titulo"]
        assert "20 semillas" not in i["descripcion"]
    c = TestClient(crear_app())
    for k in ("jugable_dificil_neptuno", "exigente"):
        d = c.get("/comparacion", params={"escenario": k}).json()
        assert d["info"]["titulo"] and "_" not in d["info"]["titulo"]
        assert all(v["titulo"] and "_" not in v["titulo"] for v in d["escenarios_info"].values())
        n = len(d.get("semillas") or [])
        assert "20 semillas" not in json.dumps(d["info"], ensure_ascii=False) or n == 20
        assert "20 semillas" not in (d.get("nota") or "") or n == 20
