"""ARX-83a: temperatura interna y aborto térmico (solo con garantia=True y con la bandera encendida)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from juego import termico  # noqa: E402
from juego.partida import Partida  # noqa: E402


@pytest.fixture
def bandera(monkeypatch):
    monkeypatch.setattr(termico, "ABORTO_TERMICO_ACTIVO", True)


def _al_sol(p):
    """Coloca al rover en una celda libre que no sea sombra (ni refugio ni junto a barranco u obstáculo)."""
    for f in range(p.mundo.tipo.shape[0]):
        for c in range(p.mundo.tipo.shape[1]):
            if p.mundo.tipo[f, c] == 0 and not termico.es_sombra(p.mundo, (f, c)):
                p.rover.posicion = (f, c)
                return
    raise AssertionError("no hay celda al sol")


def _quieta(planeta, **kw):
    return Partida(semilla=11, planeta=planeta, eventos_activos=(), **kw)


def test_bandera_apagada_por_defecto_sin_aborto_y_con_aviso():
    # ev3-d88 B, repliegue a A: sin aborto; el exceso sostenido solo avisa, una vez, y deja el código en la bitácora (R24: el aviso
    # visible es texto claro, sin código interno)
    assert termico.ABORTO_TERMICO_ACTIVO is False
    p = _quieta("Venus")
    _al_sol(p)
    for _ in range(40):
        p._tick_ambiente()
    assert p.t_int > termico.TOLERANCIA and p.estado not in ("MODO_SEGURO",)
    assert sum("pasos seguidos sobre la tolerancia" in a for a in p.avisos) == 1
    assert not any("T-SOBRE" in a for a in p.avisos)
    assert sum("T-SOBRE-TOLERANCIA" in str(m) for m in p.bitacora()["motivos"]) == 1


def test_aviso_se_repite_si_la_temperatura_baja_y_vuelve_a_subir():
    # ev3-d88 B (QA): un nuevo episodio de exceso sostenido vuelve a avisar, con una fila nueva en la bitácora
    p = _quieta("Venus")
    _al_sol(p)
    for _ in range(40):
        p._tick_ambiente()
    assert sum("pasos seguidos sobre la tolerancia" in a for a in p.avisos) == 1
    p.termico.t_int = 30.0                  # enfriamiento forzado: el exceso se corta
    p.termico.pasos_sobre_tolerancia = 0
    for _ in range(40):
        p._tick_ambiente()
    assert sum("pasos seguidos sobre la tolerancia" in a for a in p.avisos) == 2
    assert sum("T-SOBRE-TOLERANCIA" in str(m) for m in p.bitacora()["motivos"]) == 2


def test_marte_se_mantiene_bajo_la_tolerancia_en_400_pasos(bandera):
    p = _quieta("Marte")
    _al_sol(p)
    for _ in range(400):
        p._tick_ambiente()
        assert p.t_int < termico.TOLERANCIA
    assert p.estado not in ("MODO_SEGURO",)


def test_venus_al_sol_aborta_al_sexto_paso_sobre_la_tolerancia(bandera):
    p = _quieta("Venus")
    _al_sol(p)
    pasos = 0
    while p.estado != "MODO_SEGURO" and pasos < 60:
        p.mision.paso += 1
        p._tick_ambiente()
        pasos += 1
    assert p.estado == "MODO_SEGURO" and p.pasos_sobre_tolerancia == 6
    assert "V-TEMPERATURA" in set(p.bitacora()["motivos"])
    assert any("Aborto térmico" in a for a in p.avisos)


def test_en_sombra_t_int_baja(bandera):
    p = _quieta("Venus")
    _al_sol(p)
    for _ in range(5):
        p._tick_ambiente()
    alta = p.t_int
    p.rover.posicion = tuple(p.mundo.refugio)          # el refugio es sombra
    p._tick_ambiente()
    assert p.t_int < alta


def test_garantia_falsa_no_usa_temperatura(bandera):
    sin = Partida(semilla=11, planeta="Venus", garantia=False)
    assert "inferir" not in vars(sin.mision.difuso)            # el difuso sigue recibiendo 0,0
    _al_sol(sin)
    for _ in range(30):
        sin._tick_ambiente()
    assert sin.t_int == termico.T_INT_INICIAL and sin.estado != "MODO_SEGURO"


def test_r10_aparece_con_garantia_y_caliente():
    # R24: «caliente» empieza en 30 °C: la T_int inicial (20 °C) no activa R10, una T_int de 45 °C sí
    con = Partida(semilla=11, planeta="Marte", eventos_activos=())
    con.avanzar_ia()
    assert not any("R10" in str(r) for r in con.bitacora()["reglas"])
    con.termico.t_int = 45.0
    con.avanzar_ia()
    assert any("R10" in str(r) for r in con.bitacora()["reglas"])


def test_determinismo_de_la_serie_t_int():
    def serie():
        p = Partida(semilla=11, planeta="Venus")
        out = []
        for _ in range(15):
            p.avanzar_ia()
            out.append(round(p.t_int, 9))
        return out
    assert serie() == serie()


@pytest.mark.parametrize("planeta", ["Saturno", "Urano", "Neptuno", "Júpiter"])
def test_gigante_tiene_modelo_termico_frio_sin_aborto(bandera, planeta):
    # R23: antes los gigantes no tenían modelo y T_int se quedaba fija en 20 °C (error del motor, visto en Neptuno);
    # ahora se enfrían hacia su equilibrio y no hay aborto ni aviso de calor
    p = Partida(semilla=11, planeta=planeta)
    assert p.termico.activo is True
    _al_sol(p)
    for _ in range(40):
        p.avanzar_ia()
    assert p.t_int < termico.T_INT_INICIAL and p.pasos_sobre_tolerancia == 0
    assert "V-TEMPERATURA" not in set(p.bitacora()["motivos"])


# ---------- R24: el difuso ve la temperatura interna real y el supervisor enfría ----------
def test_difuso_recibe_la_temperatura_interna_sin_la_bandera():
    # comentario del evaluador: «el difuso recibe Temperatura 0 °C» con 85 a 106 °C internos. La bandera del aborto sigue apagada.
    assert termico.ABORTO_TERMICO_ACTIVO is False
    p = Partida(semilla=11, planeta="Mercurio", eventos_activos=())
    p.termico.t_int = 47.5
    p.avanzar_ia()
    assert p.mision.ultima_ia["difuso"]["temperatura"] == pytest.approx(47.5)
    assert p._entrada_difuso["temperatura"] == pytest.approx(47.5)


def test_la_sugerencia_tambien_ve_la_temperatura_interna():
    p = Partida(semilla=11, planeta="Venus", eventos_activos=())
    p.termico.t_int = 52.0
    p.sugerencia()
    assert p.mision._ultima_temperatura == pytest.approx(52.0)


def test_laboratorio_difuso_usa_la_temperatura_pedida_no_la_interna():
    p = Partida(semilla=11, planeta="Mercurio", eventos_activos=())
    p.termico.t_int = 55.0
    from difuso import FuzzyController
    frio = p.mision.difuso.inferir(10.0, 90.0, 2.0, -50.0)       # fuera del paso de juego: la temperatura que se pide
    assert frio.membresias["temperatura"]["caliente"] == 0.0


def test_difuso_modera_la_velocidad_con_calor():
    from difuso import FuzzyController
    f = FuzzyController()
    tibio = f.inferir(18.0, 95.0, 2.0, 20.0).velocidad       # condiciones ideales y T_int inicial
    caliente = f.inferir(18.0, 95.0, 2.0, 70.0).velocidad    # 70 °C: sobre la tolerancia
    assert caliente < tibio - 0.1
    assert f.inferir(18.0, 95.0, 2.0, 70.0).membresias["temperatura"]["caliente"] == 1.0
    assert f.inferir(18.0, 95.0, 2.0, 120.0).velocidad == f.inferir(18.0, 95.0, 2.0, 80.0).velocidad   # el universo satura en 80 °C


@pytest.mark.parametrize("planeta", ["Mercurio", "Venus"])
def test_el_supervisor_no_deja_pasar_la_tolerancia(planeta):
    # R24: la misión completa en planeta caliente con pausas de enfriamiento: 0 pasos sobre la tolerancia y la misión se cumple con puntos
    p = Partida(semilla=3, planeta=planeta, nivel=1, eventos_activos=())
    for _ in range(600):
        if p.estado in ("EXITO", "FRACASO", "SIN_RUTA", "MODO_SEGURO"):
            break
        p.avanzar_ia()
    assert p.estado == "EXITO"
    assert p.pasos_sobre_tolerancia == 0 and p.termico.pasos_sobre_total == 0
    assert p.pausas_enfriamiento > 0
    assert p.puntaje() > 300
    acciones = [f["accion"] for f in p.mision.log.filas]
    assert acciones.count("enfriar") == p.pausas_enfriamiento


def test_la_pausa_enfria_y_se_reanuda():
    p = Partida(semilla=3, planeta="Mercurio", nivel=1, eventos_activos=())
    p.termico.t_int = 56.0                    # a un paso de pasar el límite: el supervisor se detiene
    p.avanzar_ia()
    assert p._enfriando and p.mision.log.filas[-1]["accion"] == "enfriar" and p.mision.log.filas[-1]["velocidad"] == 0.0
    pos = tuple(p.rover.posicion)
    t_al_reanudar = None
    for _ in range(30):
        p.avanzar_ia()
        if not p._enfriando:
            t_al_reanudar = p.t_int
            break
        assert tuple(p.rover.posicion) == pos                      # quieto toda la pausa
    assert t_al_reanudar is not None and t_al_reanudar <= termico.T_REANUDAR + 0.5
    assert any("Pausa de enfriamiento" in a for a in p.avisos) and not any("T-ENFRIAR" in a for a in p.avisos)


def test_marte_y_tierra_no_hacen_pausas():
    for planeta in ("Marte", "Tierra"):
        p = Partida(semilla=3, planeta=planeta, nivel=1, eventos_activos=())
        for _ in range(60):
            if p.estado in ("EXITO", "FRACASO", "SIN_RUTA"):
                break
            p.avanzar_ia()
        assert p.pausas_enfriamiento == 0 and not any(f["accion"] == "enfriar" for f in p.mision.log.filas)


def test_pasos_sobre_tolerancia_es_el_total_no_la_racha():
    t = termico.Termico("Venus")
    t.t_int = 70.0
    for _ in range(4):
        t.paso(False)
    t.t_int = 30.0
    t.paso(True)                                      # la racha se corta
    t.t_int = 70.0
    t.paso(False)
    assert t.pasos_sobre_tolerancia == 1 and t.pasos_sobre_total == 5
