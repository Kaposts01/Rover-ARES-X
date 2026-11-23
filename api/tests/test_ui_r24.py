"""R24: lógica pura nueva de la interfaz (módulos *_datos.js con node) y comprobaciones de código de los textos."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ESTATICOS = Path(__file__).resolve().parents[1] / "static"
NODE = shutil.which("node")
sin_node = pytest.mark.skipif(NODE is None, reason="node no está instalado")


def _js(modulo: str, expresion: str):
    codigo = (f"import * as m from {json.dumps((ESTATICOS / modulo).as_uri())};"
              f"console.log(JSON.stringify({expresion}));")
    r = subprocess.run([NODE, "--input-type=module", "-"], input=codigo, capture_output=True, text=True,
                       encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _lee(nombre: str) -> str:
    return (ESTATICOS / nombre).read_text(encoding="utf-8")


# ---------- B1: convergencia del AG ----------
@sin_node
def test_convergencia_del_ag_desde_evolucion_y_desde_el_laboratorio():
    evo = {"generaciones": [{"n": 0, "mejor": 1.5, "media": 0.5}, {"n": 1, "mejor": 2.0, "media": 1.0, "peor": 0}]}
    lab = {"generaciones": [{"generacion": 0, "mejor": 3, "media": 2}, {"generacion": 1, "mejor": 4, "media": 3.5}]}
    assert _js("ag_evolucion_datos.js", f"m.serieConvergencia({json.dumps(evo)})") == [
        {"n": 0, "mejor": 1.5, "media": 0.5}, {"n": 1, "mejor": 2.0, "media": 1.0}]
    assert [f["n"] for f in _js("ag_evolucion_datos.js", f"m.serieConvergencia({json.dumps(lab)})")] == [0, 1]
    for vacio in ("null", "{}", '{"generaciones": "x"}', '{"generaciones": [null, {}]}', '{"hay_plan": false}'):
        assert _js("ag_evolucion_datos.js", f"m.serieConvergencia({vacio})") == []


def test_la_pestana_ag_ya_no_lee_el_fitness_por_paso():
    app = _lee("app.js")
    assert 'clave: "mejor"' in app and 'clave: "media"' in app and '"/ag/evolucion"' in app
    assert 'clave: "fitness", nombre: "fitness"' not in app


# ---------- B2: sin conexión ----------
@sin_node
def test_sin_recomendacion_distingue_red_de_servidor():
    red = _js("textos.js", 'm.textoSinRecomendacion({tipo:"red", status:0, motivo:""})')
    assert "no hay conexión con el servidor" in red.lower() and "partida" not in red and "modo manual" not in red
    http = _js("textos.js", 'm.textoSinRecomendacion({tipo:"http", status:409, motivo:"sin enlace con la base."})')
    assert http == "Sin recomendación: sin enlace con la base."
    assert "revisa que haya partida y modo manual" not in _js("textos.js", "m.textoSinRecomendacion(null)")
    assert "revisa que haya partida y modo manual" not in _lee("app.js")


# ---------- B6: causa y daño ----------
@sin_node
def test_causa_final_del_motor_y_respaldo_de_la_bitacora():
    def f(e):
        return _js("final_datos.js", f"m.causaFinal({json.dumps(e)})")

    assert f({"estado": "FRACASO", "causa_final": {"codigo": "T-SOBRE-TOLERANCIA", "texto": "Se sobrecalentó."}})["texto"] == "Se sobrecalentó."
    assert f({"estado": "EXITO", "causa_final": None}) is None
    # sin el campo: el último motivo relevante, traducido; luego el último aviso; si no hay nada, nada
    r = f({"estado": "FRACASO", "ultimo": {"motivos": ["V-RNA-BARRANCO", "T-SOBRE-TOLERANCIA"]}})
    assert r["texto"] == "temperatura interna sobre la tolerancia" and r["fuente"] == "bitacora"
    assert f({"estado": "FRACASO", "avisos": ["a", "T-SOBRE-TOLERANCIA: 63 °C sobre la tolerancia"]})["texto"] == "63 °C sobre la tolerancia"
    assert f({"estado": "FRACASO"}) is None
    assert f({"estado": "EXITO", "ultimo": {"motivos": ["V-RNA-BARRANCO"]}}) is None
    assert f({"estado": "FRACASO", "ultimo": {"motivos": ["FRACASO"]}}) is None


@sin_node
def test_exito_con_dano_no_celebra_sin_mas():
    e = {"estado": "EXITO", "cumplida_con_dano": {"pasos_sobre_tolerancia": 53, "texto": "Misión cumplida con daño térmico: 53 pasos sobre la tolerancia"}}
    assert _js("final_datos.js", f"m.avisoDano({json.dumps(e)})") == "Misión cumplida con daño térmico: 53 pasos sobre la tolerancia"
    assert _js("final_datos.js", 'm.avisoDano({estado:"EXITO", cumplida_con_dano:null})') is None
    assert _js("final_datos.js", 'm.avisoDano({estado:"EXITO"})') is None
    assert _js("final_datos.js", "m.avisoDano({cumplida_con_dano:{pasos_sobre_tolerancia:1}})") == "Misión cumplida con daño térmico: 1 paso sobre la tolerancia"
    assert _js("final_datos.js", 'm.tituloFinal("EXITO", true)') != _js("final_datos.js", 'm.tituloFinal("EXITO")')
    assert _js("final_datos.js", 'm.tituloFinal("EXITO")') == "¡Misión cumplida!"
    r = _js("final_datos.js", f"m.normalizarResultado({json.dumps(e)})")
    assert r["aviso_dano"].startswith("Misión cumplida con daño") and r["causa"] is None


# ---------- B7: récords anteriores ----------
@sin_node
def test_records_anteriores_se_toleran_y_se_separan():
    assert _js("records_datos.js", "m.anterioresDe({anteriores:[{semilla:1, version_puntaje:1}, null]})") == [{"semilla": 1, "version_puntaje": 1}]
    assert _js("records_datos.js", "m.anterioresDe({})") == []
    assert _js("records_datos.js", "m.anterioresDe(null)") == []
    assert _js("records_datos.js", "m.TITULO_ANTERIORES") == "Récords con la fórmula anterior (no comparables)"


# ---------- B8 y B9: semillas y escenario desde los datos ----------
DATOS_POL = {"semillas": list(range(100)), "info": {"titulo": "Partida jugable difícil en Marte (versión actual)"},
             "escenario": "jugable_dificil",
             "variantes": {"hibrido": {"exitos": 75, "n": 100, "colisiones": {"media": 0.5}}, "sin_rna": {"exitos": 80, "n": 100}}}


@sin_node
def test_semillas_y_escenario_salen_de_los_datos():
    d = json.dumps(DATOS_POL)
    assert _js("textos.js", f"m.textoSemillas({d})") == "100 semillas por variante"
    assert _js("textos.js", "m.textoSemillas({semillas:[1]})") == "1 semilla por variante"
    assert "(100 semillas por variante)" in _js("textos.js", f"m.pieBarrasPolitica({d})")
    assert "20" not in _js("textos.js", "m.PIE_BARRAS_SIN_DATOS")
    assert _js("textos.js", f"m.tituloEscenario({d}, 'otro')") == "Partida jugable difícil en Marte (versión actual)"
    # sin título del motor se usa el rótulo del selector; nunca el identificador interno
    t = _js("textos.js", 'm.tituloEscenario({escenario:"jugable_dificil_neptuno"}, "partida actual difícil · Neptuno")')
    assert t == "partida actual difícil · Neptuno" and "_" not in t
    assert "_" not in _js("textos.js", 'm.tituloEscenario({escenario:"jugable_dificil_neptuno"})')


@sin_node
def test_defensa_comparacion_y_limitaciones_con_cifras_de_los_datos():
    d = json.dumps(DATOS_POL)
    lineas = _js("defensa_datos.js", f"m.lineasComparacionVivo({d}, 'rótulo')")
    assert lineas[0] == "Partida jugable difícil en Marte (versión actual) · 100 semillas por variante"
    assert any("75/100" in x for x in lineas) and not any("20" in x for x in lineas)
    assert "no se pudo leer" in _js("defensa_datos.js", "m.lineasComparacionVivo(null)")[0].lower()
    lim = _js("defensa_datos.js", f"m.lineasLimitaciones(null, {d}, '')")
    assert lim[0].startswith("Sin partida") and "híbrido 75/100" in lim[1] and "más éxitos que el híbrido" in lim[1]
    assert all(x and x != "—" for x in lim)
    viva = _js("defensa_datos.js", 'm.lineasLimitaciones({planeta:"Marte", semilla:7, paso:12, vetos:1}, null, "")')
    assert viva[0].startswith("Partida en curso: Marte") and "no está disponible" in viva[1]


def test_no_quedan_20_semillas_escritas_a_mano():
    for ruta in ESTATICOS.glob("*"):
        if ruta.suffix not in (".js", ".html"):
            continue
        for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
            if "20 semillas" in linea:
                assert "RF-15" in linea, f"{ruta.name}:{n}: {linea.strip()[:100]}"   # solo el requisito de la consigna
    assert "comparacion?escenario=exigente" not in _lee("defensa.js")


def test_el_laboratorio_no_muestra_el_identificador_interno():
    lab = _lee("laboratorio.js")
    assert "(escenario ${escenario})" not in lab and "del escenario ${escenario}" not in lab
    assert "datos.semillas.length" not in lab    # el número sale de textoSemillas(datos)


# ---------- B5: cámara ----------
@sin_node
def test_selector_de_camara_refleja_el_modo_real():
    assert _js("camara_datos.js", 'm.valorSelectorCamara("orbita", "mapa")') == "mapa"
    assert _js("camara_datos.js", 'm.valorSelectorCamara("orbita", "todo")') == "todo"
    assert _js("camara_datos.js", 'm.valorSelectorCamara("orbita", null)') == "orbita"
    assert _js("camara_datos.js", 'm.valorSelectorCamara("cenital", "mapa")') == "cenital"


@sin_node
def test_la_camara_vuelve_a_seguir_sola():
    base = dict(siguiendo=False, modo="orbita", vistaOrbita=None, interactuando=False, segundosSinTocar=0, vehiculoFuera=False,
                seguirPermitido=True, cineVivo=False)

    def f(**k):
        return _js("camara_datos.js", f"m.debeVolverASeguir({json.dumps({**base, **k})})")

    assert f() is False                                   # recién movida a mano: no
    assert f(segundosSinTocar=7) is True                  # unos segundos sin tocar
    assert f(segundosSinTocar=7, interactuando=True) is False
    assert f(vehiculoFuera=True, segundosSinTocar=2) is True   # fuera de cuadro y quieta
    assert f(vehiculoFuera=True, segundosSinTocar=0.2) is False
    assert f(segundosSinTocar=60, vistaOrbita="todo") is False  # «Mapa completo» es una vista fija
    assert f(segundosSinTocar=60, vistaOrbita="todo", vehiculoFuera=True) is False
    assert f(segundosSinTocar=60, seguirPermitido=False) is False   # el jugador apagó el seguimiento en Opciones
    assert f(segundosSinTocar=60, modo="primera") is False
    assert f(segundosSinTocar=60, siguiendo=True) is False
    assert f(segundosSinTocar=60, cineVivo=True) is False
    assert _js("camara_datos.js", 'm.hayQueOfrecerSeguir({siguiendo:false, modo:"orbita", cineVivo:false})') is True
    assert _js("camara_datos.js", 'm.hayQueOfrecerSeguir({siguiendo:true, modo:"orbita", cineVivo:false})') is False


# ---------- B10, B11 ----------
def test_los_textos_compuestos_usan_el_articulo_correcto():
    app = _lee("app.js")
    assert not re.search(r"\b(a|de) \$\{elVehiculo\(", app)
    assert "Celda frente ${alVehiculo(vh)}" in app and "La cámara sigue ${alVehiculo(vh)}" in app


@sin_node
def test_motivos_sin_traducir_y_ruta_con_contraste():
    assert _js("textos.js", 'm.nombreMotivo("FALTAN-OBJETIVOS")') == "faltan sitios por visitar"
    for planeta in ("Neptuno", "Urano", "Saturno", "Tierra", "Marte", "Júpiter"):
        e = _js("planeta_datos.js", f'm.estiloRuta("{planeta}")')
        assert e["plan"] != e["real"] and e["borde"] not in (e["plan"], e["real"])
        assert e["radioPlan"] >= 0.06 and e["radioBorde"] > 0
    assert _js("planeta_datos.js", 'm.estiloRuta("Urano")')["claro"] is True
    assert _js("planeta_datos.js", 'm.estiloRuta("Neptuno")')["claro"] is False


def test_h_drones_no_parte_la_palabra():
    css = _lee("estilos.css")
    regla = css[css.index("#h-drones { flex"):].split("}")[0]
    assert "word-break: normal" in regla and "hyphens: none" in regla
    assert "break-all" not in css


def test_los_importadores_usan_una_sola_version():
    versiones = set()
    for ruta in ESTATICOS.glob("*"):
        if ruta.suffix in (".js", ".html"):
            versiones |= set(re.findall(r"\?v=([A-Za-z0-9]+)", ruta.read_text(encoding="utf-8")))
    assert versiones == {"r24"}


def test_cerrar_el_laboratorio_con_esc_no_abre_la_pausa():
    lab = _lee("laboratorio.js")
    linea = [l for l in lab.splitlines() if 'ev.key === "Escape" && !$("laboratorio")' in l][0]
    assert "stopPropagation()" in linea
