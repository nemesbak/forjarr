"""Las reglas de calidad y ahorro de una conversión, en un solo sitio y sin E/S.

Cada función recibe lo medido y devuelve None (seguir) o el resultado que el nodo envía al servidor:
{"estado": "saltado" | "solo_cpu", "motivo": …, más datos}. «solo_cpu» = repetir con el procesador, que da más calidad
por byte, cuando el motor era una gráfica y el perfil lo permite.
"""

MARGEN_PRUEBA = 2.0       # la estimación con muestras tiene un error de ±2 puntos de VMAF
HOLGURA_PRUEBA = 0.03     # y de ±3 % en el tamaño
HOLGURA_RITMO = 1.05      # a mitad de conversión: 5 % de tolerancia antes de cortar


# códecs de edición y archivo (ProRes, DNxHR, FFV1): salen más grandes a propósito; ni tope de tamaño ni VMAF
SIN_AHORRO = ("prores", "dnxhr", "ffv1")


def efectivo(prf):
    """Objetivo «espacio» (como Tdarr): se convierte siempre, sin medir la calidad, sin muestras, sin calidad a medida y
    sin repetir con el procesador. Solo se exige que el nuevo pese menos que el original; las comprobaciones de que el
    archivo está entero (duración, pistas) siguen igual. Se aplica en el servidor: los nodos viejos también lo cumplen."""
    if prf.get("objetivo") != "espacio" or prf.get("codec") in SIN_AHORRO or prf.get("codec") == "copiar":
        return prf
    return dict(prf, vmaf=False, vmaf_gpu=0, vmaf_cpu=0, prueba=False, calidad_auto=False, a_cpu_si_falla=False,
                max_ratio=1.0)


def minimo(prf, motor):
    if prf.get("codec") in SIN_AHORRO:
        return 0.0
    return float(prf.get("vmaf_cpu" if motor == "cpu" else "vmaf_gpu") or 0)


def tope(prf):
    if prf.get("codec") in SIN_AHORRO:
        return 99.0
    return float(prf.get("max_ratio") or 0.85)


def a_cpu(prf, motor):
    """¿Se puede repetir con el procesador? Solo si era una gráfica, el perfil lo permite y tiene el procesador entre sus motores."""
    return motor != "cpu" and prf.get("a_cpu_si_falla", True) and "cpu" in (prf.get("motores") or [])


def _o_cpu(prf, motor, motivo_cpu, saltado):
    return {"estado": "solo_cpu", "motivo": f"{motor}: {motivo_cpu}"} if a_cpu(prf, motor) else dict(estado="saltado", **saltado)


def subir_calidad(vmaf, m):
    """La prueba no llega al mínimo: se prueba con más calidad (CRF/QP más bajo) antes de dar el archivo por perdido."""
    return vmaf is not None and bool(m) and vmaf < m


def tras_prueba(prf, motor, ratio, vmaf):
    """Tras la prueba con muestras: ratio estimado (nuevo/original) y VMAF estimado, cualquiera puede ser None."""
    m = minimo(prf, motor)
    if vmaf is not None and m and vmaf < m - MARGEN_PRUEBA:
        return _o_cpu(prf, motor, f"prueba con VMAF {vmaf:.1f}", {"motivo": f"calidad baja (prueba, VMAF {vmaf:.1f})", "vmaf": vmaf})
    if ratio is not None and ratio > tope(prf) + HOLGURA_PRUEBA:
        return _o_cpu(prf, motor, f"prueba, ~{ratio:.0%} del original", {"motivo": f"no compensa (prueba, ~{ratio:.0%})"})
    return None


def a_ritmo(prf, motor, size, escrito, pct, seg=None):
    """Durante la conversión: si al ritmo actual el archivo va a pesar más de lo permitido, no merece la pena seguir."""
    if pct < 15 or not size:
        return None
    previsto = escrito / (pct / 100)
    if previsto <= tope(prf) * size * HOLGURA_RITMO:
        return None
    txt = f"no compensa: iba a ~{previsto / size:.0%} del original"
    return _o_cpu(prf, motor, txt, {"motivo": txt, "seg": seg})


# fallos del entorno (permisos, disco, archivo que ya no está): con el procesador fallaría igual, no se repite en CPU
ENTORNO = ("permission denied", "no such file", "no space left", "read-only file system", "access is denied",
           "winerror 2", "winerror 3", "winerror 5")


def es_entorno(error):
    e = str(error).lower()
    return any(x in e for x in ENTORNO)


def tras_fallo(prf, motor, error):
    """ffmpeg terminó con error. None = es un fallo de verdad (cuenta como intento)."""
    if a_cpu(prf, motor) and not es_entorno(error):
        return {"estado": "solo_cpu", "motivo": f"{motor}: ffmpeg {error}"[:500]}
    return None


def final(prf, motor, size, nuevo, vmaf, seg):
    """Con el archivo terminado y medido. None = se entrega."""
    m = minimo(prf, motor)
    if vmaf is not None and vmaf < m:
        if a_cpu(prf, motor):
            return {"estado": "solo_cpu", "motivo": f"VMAF {vmaf:.1f} < {m:g}", "vmaf": vmaf, "seg": seg}
        return {"estado": "saltado", "motivo": f"calidad baja (VMAF {vmaf:.1f} < {m:g})", "vmaf": vmaf, "seg": seg, "nuevo": nuevo}
    if nuevo > tope(prf) * size:
        return {"estado": "saltado", "motivo": f"no compensa ({nuevo / size:.0%})", "vmaf": vmaf, "seg": seg, "nuevo": nuevo}
    return None
