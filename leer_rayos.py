"""Rayos del satélite GOES-19 (GLM) cerca de Bogotá, para el servicio de alertas de lluvia.

Corre en GitHub Actions cada 10 minutos. Lee los archivos públicos de NOAA en AWS
(bucket noaa-goes19, producto GLM-L2-LCFA, un archivo cada 20 s), toma los destellos
de buena calidad a <= 150 km de Bogotá y los envía al servicio.
Variable de entorno: URL_RAYOS = https://<servicio>/rayos/<clave>
"""
import io
import json
import math
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import h5py
import numpy as np

BUCKET = "https://noaa-goes19.s3.amazonaws.com"
CENTRO = (4.65, -74.10)  # Bogotá
RADIO_KM = 150
VENTANA_MIN = 22         # el servicio usa los últimos 10 min y compara con los 10 anteriores
NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
# Cloudflare rechaza (error 1010) el nombre por defecto de urllib; el lector se identifica con uno propio
CABECERAS = {"user-agent": "alerta-lluvia-rayos/1.0 (+https://github.com/gerardomurcia/alerta-lluvia-rayos)"}


def abrir(url, timeout, datos=None):
    cab = dict(CABECERAS)
    if datos is not None:
        cab["content-type"] = "application/json"
    return urllib.request.urlopen(urllib.request.Request(url, data=datos, headers=cab, method="POST" if datos is not None else "GET"), timeout=timeout)


def inicio_archivo(clave):
    """Hora de inicio en el nombre: ..._s20263612000000_... = año 2026, día 361, 20:00:00.0"""
    m = re.search(r"_s(\d{4})(\d{3})(\d{2})(\d{2})(\d{2})(\d)_", clave)
    if not m:
        return None
    a, d, h, mi, s, dec = (int(x) for x in m.groups())
    return datetime(a, 1, 1, tzinfo=timezone.utc) + timedelta(days=d - 1, hours=h, minutes=mi, seconds=s + dec / 10)


def listar(ahora):
    claves = []
    for horas_atras in (1, 0):
        t = ahora - timedelta(hours=horas_atras)
        prefijo = f"GLM-L2-LCFA/{t:%Y}/{t.timetuple().tm_yday:03d}/{t:%H}/"
        with abrir(f"{BUCKET}/?list-type=2&prefix={prefijo}", 30) as r:
            raiz = ET.fromstring(r.read())
        claves += [c.find("s3:Key", NS).text for c in raiz.findall("s3:Contents", NS)]
    desde = ahora - timedelta(minutes=VENTANA_MIN)
    return [c for c in claves if (inicio_archivo(c) or desde) > desde]


def distancia_km(lat, lon, lat0, lon0):
    k = math.pi / 180
    dlat, dlon = (lat - lat0) * k, (lon - lon0) * k
    a = np.sin(dlat / 2) ** 2 + math.cos(lat0 * k) * np.cos(lat * k) * np.sin(dlon / 2) ** 2
    return 2 * 6371 * np.arcsin(np.sqrt(a))


def destellos_de(contenido, inicio):
    """Destellos de buena calidad (flag 0) a <= RADIO_KM de Bogotá: [[lat, lon, segundos_unix], ...]"""
    with h5py.File(io.BytesIO(contenido), "r") as f:
        lat = f["flash_lat"][:].astype(float)
        lon = f["flash_lon"][:].astype(float)
        calidad = f["flash_quality_flag"][:]
    if lat.size == 0:
        return []
    ok = (calidad == 0) & (distancia_km(lat, lon, *CENTRO) <= RADIO_KM)
    t = int(inicio.timestamp())
    return [[round(float(a), 3), round(float(o), 3), t] for a, o in zip(lat[ok], lon[ok])]


def bajar(clave):
    with abrir(f"{BUCKET}/{clave}", 60) as r:
        return clave, r.read()


def main():
    url = os.environ.get("URL_RAYOS", "").strip()
    if not url:
        sys.exit("Falta URL_RAYOS")
    ahora = datetime.now(timezone.utc)
    claves = listar(ahora)
    if not claves:
        sys.exit("NOAA no tiene archivos recientes")
    destellos = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for clave, contenido in ex.map(bajar, claves):
            destellos += destellos_de(contenido, inicio_archivo(clave))
    inicios = [inicio_archivo(c) for c in claves]
    cuerpo = {"desde": int(min(inicios).timestamp()), "hasta": int(max(inicios).timestamp()) + 20, "destellos": destellos}
    with abrir(url, 30, json.dumps(cuerpo).encode()) as r:
        print(f"{len(claves)} archivos, {len(destellos)} destellos a <= {RADIO_KM} km; servicio: {r.status} {r.read().decode()[:200]}")


if __name__ == "__main__":
    main()
