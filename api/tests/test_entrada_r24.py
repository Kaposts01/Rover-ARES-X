"""R24: guardián de teclado (entrada_datos.js) con node, y comprobaciones de código de los atajos y de la velocidad/veto."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ESTATICOS = Path(__file__).resolve().parents[1] / "static"
NODE = shutil.which("node")
sin_node = pytest.mark.skipif(NODE is None, reason="node no está instalado")


def _js(expresion: str):
    codigo = (f"import * as m from {json.dumps((ESTATICOS / 'entrada_datos.js').as_uri())};"
              f"console.log(JSON.stringify({expresion}));")
    r = subprocess.run([NODE, "--input-type=module", "-"], input=codigo, capture_output=True, text=True,
                       encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@sin_node
@pytest.mark.parametrize("objetivo,esperado", [
    ("{tagName:'INPUT', type:'text'}", True),
    ("{tagName:'INPUT', type:'number'}", True),
    ("{tagName:'INPUT'}", True),
    ("{tagName:'input', type:'search'}", True),
    ("{tagName:'TEXTAREA'}", True),
    ("{tagName:'SELECT'}", True),
    ("{tagName:'DIV', isContentEditable:true}", True),
    ("{tagName:'DIV', getAttribute:(n)=>n==='contenteditable'?'':null}", True),
    ("{tagName:'DIV', getAttribute:(n)=>n==='contenteditable'?'false':null}", False),
    ("{tagName:'INPUT', type:'checkbox'}", False),
    ("{tagName:'INPUT', type:'radio'}", False),
    ("{tagName:'BUTTON'}", False),
    ("{tagName:'BODY'}", False),
    ("null", False),
])
def test_es_campo_de_texto(objetivo, esperado):
    assert _js(f"m.esCampoDeTexto({objetivo})") is esperado


@sin_node
def test_atajo_de_juego_permitido():
    assert _js("m.atajoDeJuegoPermitido({tagName:'BODY'}, {})") is True
    assert _js("m.atajoDeJuegoPermitido({tagName:'INPUT', type:'text'}, {})") is False
    assert _js("m.atajoDeJuegoPermitido({tagName:'BODY'}, {menuVisible:true})") is False
    assert _js("m.atajoDeJuegoPermitido({tagName:'BODY'}, {modalVisible:true})") is False


def test_todos_los_atajos_pasan_por_el_guardian():
    """Ningún keydown de la partida comprueba a mano los campos: usan esCampoDeTexto / atajosPermitidos."""
    app = (ESTATICOS / "app.js").read_text(encoding="utf-8")
    assert '["INPUT", "SELECT", "TEXTAREA"]' not in app
    assert "esCampoDeTexto(ev.target)" in app and "atajoDeJuegoPermitido" in app
    # el atajo de conducción está detrás del guardián (después de comprobar menú y diálogos)
    cuerpo = app[app.index("const rumbo = RUMBO_TECLA[ev.key]") - 1500:app.index("const rumbo = RUMBO_TECLA[ev.key]")]
    assert "if (!atajosPermitidos(ev)) return;" in cuerpo


def test_la_pausa_copia_la_velocidad_de_la_barra():
    app = (ESTATICOS / "app.js").read_text(encoding="utf-8")
    assert "function sincronizarVelocidadPausa" in app
    assert re.search(r'getElementById\("velocidad"\)\.addEventListener\("change", sincronizarVelocidadPausa\)', app)


def test_el_veto_siempre_se_envia_al_crear_la_partida():
    app = (ESTATICOS / "app.js").read_text(encoding="utf-8")
    assert 'config.control !== "manual" || config.veto' not in app
