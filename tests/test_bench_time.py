from kansodb.utils.bench_time import medir_tiempo


def test_medir_tiempo_returns_result_and_prints_duration(capsys):
    @medir_tiempo
    def suma(a, b):
        return a + b

    assert suma(2, 3) == 5
    assert suma.__name__ == "suma"

    out = capsys.readouterr().out
    assert "[suma] tardó" in out
    assert "ms" in out
