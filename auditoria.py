"""Refaz os números publicados por outro caminho e compara.

    python auditoria.py

Lê só a bronze e o JSON que vai para o site: não usa dbt nem o warehouse. O SQL só soma
a bronze por CNPJ e município; grupo, liderança, HHI e porte são refeitos em Python.
Sai com código 1 se algo não bater.
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parent
PUB = json.loads((RAIZ / "saida" / "banda-larga.json").read_text(encoding="utf-8"))
RES: list[dict] = []


def confere(item: str, publicado: float, refeito: float, folga: float = 0.0) -> None:
    ok = abs(publicado - refeito) <= folga + 1e-9
    RES.append({"item": item, "publicado": publicado, "refeito": round(float(refeito), 4), "folga": folga, "ok": bool(ok)})


def main() -> int:
    # O padrão do DuckDB é 80% da memória da máquina: no PC, com outras coisas abertas, tem teto.
    con = duckdb.connect(config={} if os.environ.get("CI") else {"memory_limit": "3GB"})
    bronze = f"read_parquet('{(RAIZ / 'data/bronze/acessos').as_posix()}/*.parquet', union_by_name=true)"
    con.execute(f"""create table b as select ano::int * 100 + mes::int as am, cnpj, codigo_ibge_municipio as mun, uf, meio_de_acesso = 'Fibra' as fibra,
        grupo_economico as grupo, porte_da_prestadora as porte, coalesce(trim(tipo_de_produto) = 'M2M', false) as m2m, sum(acessos::bigint)::bigint as n from {bronze} group by all""")  # noqa: S608 caminho e colunas fixos no código, sem entrada externa
    so_digitos = lambda s: re.sub(r"\D", "", s).zfill(14)  # noqa: E731

    # Cadastro de cada CNPJ no mês mais novo em que aparece; no empate vale o maior volume numa linha.
    cad: dict = {}
    for cnpj, am, grupo, porte, n in con.execute("select cnpj, am, grupo, porte, sum(n) from b group by all").fetchall():
        c = so_digitos(cnpj)
        g = (grupo or "").strip().upper()
        k = (am, n)
        if c not in cad or k > cad[c][0]:
            cad[c] = (k, f"G:{g}" if g not in ("", "OUTROS") else f"R:{c[:8]}", (porte or "").strip())

    br = PUB["brasil"]
    ams = [int(m.replace("-", "")) for m in br["mes"]]
    tot, fib, peq, prest = Counter(), Counter(), Counter(), defaultdict(set)
    for am, cnpj, fibra, n in con.execute("select am, cnpj, fibra, sum(n) from b group by all").fetchall():
        c = so_digitos(cnpj)
        tot[am] += n
        fib[am] += n * bool(fibra)
        peq[am] += n * (cad[c][2] == "Pequeno Porte")
        prest[am].add(c)
    confere("Brasil: meses na série", len(ams), len(tot))
    confere("Brasil: maior diferença em acessos", 0, max(abs(tot[a] - v) for a, v in zip(ams, br["acessos"], strict=True)))
    confere("Brasil: maior diferença na parte da fibra", 0, max(abs(fib[a] / tot[a] - v) for a, v in zip(ams, br["fibra"], strict=True)), 0.0001)
    confere("Brasil: maior diferença na parte dos pequenos", 0, max(abs(peq[a] / tot[a] - v) for a, v in zip(ams, br["pequenos"], strict=True)), 0.0001)
    of = con.execute(f"select * from read_parquet('{(RAIZ / 'data/bronze/total_oficial.parquet').as_posix()}') limit 0").description  # noqa: S608 caminho e colunas fixos no código, sem entrada externa
    nomes = [d[0] for d in of]
    oficial = {int(a) * 100 + int(m): int(v) for a, m, v in con.execute(
        f"select ano, mes, sum(acessos::bigint) from read_parquet('{(RAIZ / 'data/bronze/total_oficial.parquet').as_posix()}') group by all").fetchall()} if {"ano", "mes", "acessos"} <= set(nomes) else {}  # noqa: S608 caminho e colunas fixos no código, sem entrada externa
    confere("Anatel: maior diferença para o total oficial", 0, max(abs(oficial.get(a, -1) - tot[a]) for a in ams))

    # Mês de referência: o último com 98% do pico de prestadoras de 12 meses.
    qtd = [len(prest[a]) for a in ams]
    ref_i = max(i for i in range(len(ams)) if qtd[i] >= 0.98 * max(qtd[max(0, i - 12): i + 1]))
    confere("Mês de referência (posição na série)", br["provisorio"].index(True) - 1 if True in br["provisorio"] else len(ams) - 1, ref_i)
    ref = ams[ref_i]

    mun, uf_t, conc, antes = defaultdict(lambda: [0, 0, 0, Counter()]), defaultdict(lambda: [0, 0, 0]), Counter(), defaultdict(lambda: [0] * 6)
    for m, u, cnpj, fibra, m2m, n in con.execute(f"select mun, uf, cnpj, fibra, m2m, sum(n) from b where am = {ref} group by all").fetchall():  # noqa: S608 caminho e colunas fixos no código, sem entrada externa
        _, k, porte = cad[so_digitos(cnpj)]
        p = porte == "Pequeno Porte"
        # Município fica sem M2M (chip em máquina); estado e país ficam com tudo.
        for alvo in ((uf_t[u.strip().upper()],) if m2m else (mun[m.strip().zfill(7)], uf_t[u.strip().upper()])):
            alvo[0] += n
            alvo[1] += n * bool(fibra)
            alvo[2] += n * p
        if not m2m:
            mun[m.strip().zfill(7)][3][k] += n
        conc[k] += n
    for m, am, n in con.execute(f"select mun, am, sum(n) from b where not m2m and am in {tuple(ams[ref_i - 6:ref_i])} group by all").fetchall():  # noqa: S608 caminho e colunas fixos no código, sem entrada externa
        antes[m.strip().zfill(7)][ams.index(am) - ref_i + 6] = n

    P = PUB["municipio"]
    dif = Counter()
    for i, cod in enumerate(P["cod"]):
        t, f, p, ks = mun[cod]
        partes = [v / t for v in ks.values()]
        dif["acessos"] += t != P["acessos"][i]
        dif["fibra"] += abs(f / t - P["fibra"][i]) > 0.0006
        dif["pequenos"] += abs(p / t - P["pequenos"][i]) > 0.0006
        dif["parte da líder"] += abs(max(partes) - P["parte_lider"][i]) > 0.0006
        dif["HHI"] += abs(sum((x * 100) ** 2 for x in partes) - P["hhi"][i]) > 0.51
        dif["concorrentes"] += len(partes) != P["concorrentes"][i]
        base = [x for x in antes[cod] if x]
        dif["leitura instável"] += bool(base and abs(t / statistics.median(base) - 1) > 0.25) != P["instavel"][i]
    confere("Municípios: quantidade", len(P["cod"]), len(mun))
    for k, v in dif.items():
        confere(f"Municípios: linhas com {k} diferente", 0, v)
    U = PUB["uf"]
    confere("Estados: maior diferença em qualquer medida", 0, max(max(abs(uf_t[u][0] - a), abs(uf_t[u][1] / uf_t[u][0] - f), abs(uf_t[u][2] / uf_t[u][0] - p))
            for u, a, f, p in zip(U["uf"], U["acessos"], U["fibra"], U["pequenos"], strict=True)), 0.0001)
    C = PUB["concorrente"]
    confere("Dez maiores: maior diferença em acessos", 0, max(abs(a - b) for a, b in zip(
        sorted((a for a, t in zip(C["acessos"], C["top10"], strict=True) if t), reverse=True), [v for _, v in conc.most_common(10)], strict=True)))
    return fechar()


def fechar() -> int:
    for x in RES:
        print(f"{'ok   ' if x['ok'] else 'FALHA'} {x['item']:<52} publicado {x['publicado']:>14,.4f}   refeito {x['refeito']:>14,.4f}")
    bons = sum(x["ok"] for x in RES)
    print(f"\n{bons} de {len(RES)} conferências bateram")
    (RAIZ / "observabilidade" / "auditoria.json").write_text(json.dumps(
        {"feita_em": date.today().isoformat(), "conferencias": len(RES), "bateram": bons, "itens": RES}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if bons == len(RES) else 1


if __name__ == "__main__":
    sys.exit(main())
