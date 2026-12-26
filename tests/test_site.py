from pipeline.site import malha


def _f(cod, tipo, coord):
    return {"properties": {"codarea": cod}, "geometry": {"type": tipo, "coordinates": coord}}


def test_malha_guarda_todos_os_aneis_e_ignora_municipio_sem_dado():
    anel = [[-50.0, -10.0], [-49.0, -10.0], [-49.0, -11.0], [-50.0, -10.0]]
    m = malha({"features": [_f("2", "MultiPolygon", [[anel], [anel]]), _f("9", "Polygon", [anel])]}, {"1": 0, "2": 1})
    assert len(m) == 2 * (2 + 2 * 4) and m[0] == 1 and m[1] == 4


def test_malha_descarta_anel_que_some_na_grade():
    ponto = [[-50.0, -10.0], [-50.00001, -10.0], [-50.0, -10.00001]]
    assert len(malha({"features": [_f("1", "Polygon", [ponto])]}, {"1": 0})) == 0
