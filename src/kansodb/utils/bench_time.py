import time
from functools import wraps


def medir_tiempo(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        inicio = time.perf_counter()
        resultado = func(*args, **kwargs)
        fin = time.perf_counter()

        duracion_ms = (fin - inicio) * 1000
        print(f"[{func.__name__}] tardó {duracion_ms:.3f} ms")
        return resultado

    return wrapper