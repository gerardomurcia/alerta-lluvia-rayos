import os
from datetime import datetime, timezone

import h5py
import numpy as np

import leer_rayos as lr

MUESTRA = os.path.join(os.path.dirname(__file__), "glm-muestra.nc")  # archivo real de NOAA, 27-dic-2026 20:00 UTC


def test_hora_del_nombre():
    t = lr.inicio_archivo("GLM-L2-LCFA/2026/361/20/OR_GLM-L2-LCFA_G19_s20263612000000_e20263612000200_c20263612000214.nc")
    assert t == datetime(2026, 12, 27, 20, 0, 0, tzinfo=timezone.utc)


def test_archivo_real_se_lee_y_filtra():
    with open(MUESTRA, "rb") as f:
        contenido = f.read()
    with h5py.File(MUESTRA, "r") as f:
        total = f["flash_lat"].shape[0]
    assert total == 614                      # destellos en todo el campo del satélite
    d = lr.destellos_de(contenido, datetime(2026, 12, 27, 20, tzinfo=timezone.utc))
    assert d == []                           # ninguno cerca de Bogotá a esa hora (día seco)


def test_filtro_por_distancia_y_calidad(tmp_path):
    p = tmp_path / "f.nc"
    with h5py.File(p, "w") as f:
        f["flash_lat"] = np.array([4.70, 4.65, 6.25, 4.66], dtype="f4")   # Suba, Bogotá, Medellín, Bogotá
        f["flash_lon"] = np.array([-74.09, -74.10, -75.56, -74.11], dtype="f4")
        f["flash_quality_flag"] = np.array([0, 0, 0, 3], dtype="i2")      # el último es de mala calidad
    d = lr.destellos_de(p.read_bytes(), datetime(2026, 12, 27, 20, tzinfo=timezone.utc))
    assert [x[:2] for x in d] == [[4.7, -74.09], [4.65, -74.1]]
    assert all(x[2] == 1798401600 for x in d)


def test_se_identifica_con_nombre_propio(monkeypatch):
    vistas = []

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): pass

    monkeypatch.setattr(lr.urllib.request, "urlopen", lambda req, timeout: vistas.append(req) or R())
    lr.abrir("https://w/rayos/x", 30, b"{}")
    assert vistas[0].get_header("User-agent").startswith("alerta-lluvia-rayos/")
    assert vistas[0].get_method() == "POST"
