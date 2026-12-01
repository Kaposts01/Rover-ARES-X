"""El constructor del notebook une los módulos en un solo espacio de nombres (ev3-d03)."""
import pytest

pytest.importorskip("nbformat")

import construir_notebook as cn


def test_quita_import_simulador_y_los_from():
    texto = "import numpy as np\nimport simulador\nfrom simulador import (A,\n    B)\nfrom rna import X\nx = 1"
    assert cn.quitar_imports_locales(texto) == "import numpy as np\nx = 1"


def test_ninguna_celda_de_modulo_importa_un_modulo_local():
    for nombre in cn.MODULOS:
        for linea in cn.codigo_modulo(nombre).splitlines():
            assert not cn.IMPORT_LOCAL.match(linea), (nombre, linea)


def test_solo_la_celda_del_simulador_define_el_alias():
    assert cn.codigo_modulo("simulador.py").endswith(cn.ALIAS_SIMULADOR)
    assert "_ModuloEnNotebook()" not in cn.codigo_modulo("rna.py")


def test_el_alias_simulador_lee_y_escribe_las_globales_del_notebook():
    espacio = {}
    exec("MUNDO_V1 = False\n" + cn.ALIAS_SIMULADOR, espacio)
    exec("def leer():\n    return MUNDO_V1\n", espacio)
    alias = espacio["simulador"]
    assert alias.MUNDO_V1 is False
    alias.MUNDO_V1 = True
    assert espacio["leer"]() is True
    with pytest.raises(AttributeError):
        alias.NO_EXISTE
