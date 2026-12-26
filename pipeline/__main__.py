"""Uma execução do pipeline, de ponta a ponta.

    python -m pipeline            # ingestão incremental → dbt build → publicação
    python -m pipeline --forcar   # recarrega toda a bronze, mesmo sem mudança

Toda execução, boa ou ruim, deixa uma linha em observabilidade/run_log.json:
quanto tempo cada etapa levou, quanto foi baixado, quantas linhas entraram,
quantos testes passaram, de quando é o dado mais novo. É dali que o painel do
página do projeto lê. Execução que falha também grava a linha (com o erro) antes de sair
com código 1: falha que não aparece no painel é falha que ninguém vê.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
import uuid
from datetime import date, datetime, timezone

from . import config
from .ingestao import ingerir
from .publicacao import publicar
from .site import exportar

HISTORICO_MAXIMO = 500


def _rodar_dbt() -> dict:
    """`dbt build` em processo separado; o resultado vem do run_results.json.

    Processo separado porque o adaptador do DuckDB mantém o arquivo do banco
    aberto até o processo acabar, e a publicação precisa abri-lo depois.
    """
    projeto = config.RAIZ / "dbt"
    env = {
        **os.environ,
        "BL_BRONZE": config.BRONZE.as_posix(),
        "BL_WAREHOUSE": config.WAREHOUSE.as_posix(),
    }
    proc = subprocess.run(
        [sys.executable, "-m", "dbt.cli.main", "build",
         "--project-dir", str(projeto), "--profiles-dir", str(projeto)],
        env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    resultados = projeto / "target" / "run_results.json"
    if not resultados.exists():
        raise RuntimeError(f"dbt não gerou run_results.json: {proc.stdout[-800:]}{proc.stderr[-800:]}")
    dados = json.loads(resultados.read_text(encoding="utf-8"))

    contagem = {"modelos_ok": 0, "testes_ok": 0, "testes_alerta": 0, "testes_falha": 0, "erros": 0}
    problemas = []
    for r in dados["results"]:
        tipo = r["unique_id"].split(".")[0]
        status = r["status"]
        nome = r["unique_id"].split(".")[2]
        if tipo == "test":
            chave = {"pass": "testes_ok", "warn": "testes_alerta", "fail": "testes_falha"}.get(status, "erros")
            contagem[chave] += 1
            if status != "pass":
                problemas.append({"teste": nome, "status": status, "linhas": r.get("failures")})
        elif status == "success":
            contagem["modelos_ok"] += 1
        else:
            contagem["erros"] += 1
            problemas.append({"modelo": nome, "status": status, "mensagem": (r.get("message") or "")[:300]})
    contagem["problemas"] = problemas
    contagem["sucesso"] = proc.returncode == 0
    return contagem


def _gravar_registro(registro: dict) -> None:
    config.RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    historico = []
    if config.RUN_LOG.exists():
        historico = json.loads(config.RUN_LOG.read_text(encoding="utf-8"))
    historico.append(registro)
    historico = historico[-HISTORICO_MAXIMO:]
    tmp = config.RUN_LOG.with_suffix(".tmp")
    tmp.write_text(json.dumps(historico, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, config.RUN_LOG)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pipeline")
    ap.add_argument("--forcar", action="store_true", help="recarrega a bronze inteira")
    args = ap.parse_args(argv)

    inicio = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    reg: dict = {
        "run_id": uuid.uuid4().hex[:12],
        "inicio": inicio.isoformat(timespec="seconds"),
        "gatilho": os.environ.get("GITHUB_EVENT_NAME", "local"),
        "commit": os.environ.get("GITHUB_SHA", "")[:7] or None,
        "etapas_s": {},
    }
    try:
        t = time.perf_counter()
        ing = ingerir(forcar=args.forcar)
        reg["etapas_s"]["ingestao"] = round(time.perf_counter() - t, 1)
        reg.update(
            fonte_last_modified=ing.fonte_last_modified,
            mb_baixados=round(ing.bytes_baixados / 1e6, 1),
            mb_fonte=round(ing.tamanho_fonte / 1e6, 1),
            arquivos_carregados=len(ing.membros_carregados),
            arquivos_pulados=len(ing.membros_pulados),
            arquivos_novos=ing.membros_carregados,
            linhas_bronze=sum(ing.linhas_bronze.values()),
        )

        t = time.perf_counter()
        dbt = _rodar_dbt()
        reg["etapas_s"]["dbt"] = round(time.perf_counter() - t, 1)
        reg.update({k: v for k, v in dbt.items() if k != "sucesso"})
        if not dbt["sucesso"]:
            raise RuntimeError(f"dbt build reprovou: {dbt['problemas']}")

        t = time.perf_counter()
        pub = publicar()
        reg["etapas_s"]["publicacao"] = round(time.perf_counter() - t, 1)
        reg.update(pub)
        exportar()

        ultima = date.fromisoformat(pub["ultima_competencia"])
        reg["dias_desde_ultima_competencia"] = (date.today() - ultima).days
        reg["status"] = "alerta" if dbt["testes_alerta"] else "sucesso"
        codigo = 0
    except Exception as exc:  # noqa: BLE001 — a execução registra e devolve código 1
        reg["status"] = "falha"
        reg["erro"] = f"{type(exc).__name__}: {exc}".replace(str(config.RAIZ), ".").replace(config.RAIZ.as_posix(), ".")[:500]
        traceback.print_exc()
        codigo = 1

    reg["fim"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    reg["duracao_s"] = round(time.perf_counter() - t0, 1)
    _gravar_registro(reg)
    print(json.dumps({k: v for k, v in reg.items() if k != "problemas"}, ensure_ascii=False, indent=1))
    return codigo


if __name__ == "__main__":
    sys.exit(main())
