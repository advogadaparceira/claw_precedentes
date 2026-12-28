"""Comando de linha de comando do claw_precedentes."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from claw_precedentes import __version__, execucao, registro
from claw_precedentes.banco.conexao import abrir, abrir_para_migracao
from claw_precedentes.banco.migracoes import aplicar
from claw_precedentes.coleta.captura import cliente_da_fonte
from claw_precedentes.coleta.http import (
    AcessoBloqueado,
    AcessoProibido,
    ClienteHttp,
    FalhaDeAcesso,
    Rodada,
    TetoDeAcessos,
)
from claw_precedentes.config import Config, carregar_config
from claw_precedentes.fontes import (
    pangea,
    pangea_bnp,
    pangea_bnp_tribunais,
    stf_paginas_sumulas,
    stf_planilha_rg,
    stf_repercussao_geral,
    stf_sumulas,
    stf_sumulas_vinculantes,
    stf_temas_sem_tese,
    stj_sumulas_pdf,
    stm_sumulas,
    tjam_irdr,
    tjba_sumulas,
    tjce_sumulas,
    tjdft_iac,
    tjdft_irdr,
    tjdft_sumulas,
    tjmg_sumulas,
    tjmmg_sumulas,
    tjms_iac,
    tjms_irdr,
    tjms_sumulas,
    tjpb_irdr,
    tjpr_irdr,
    tjrj_iac,
    tjrj_irdr,
    tjrs_iac,
    tjrs_irdr,
    tjsc_sumulas,
    tjsp_iac,
    tjsp_irdr,
    tjsp_sumulas,
    tjsp_turma_uniformizacao,
    tnu_questoes_ordem,
    tnu_sumulas,
    tnu_temas,
    trf2_sumulas,
    trf4_iac,
    trf4_irdr,
    trf4_sumulas,
    trf5_iac,
    trf5_irdr,
    trf6_iac,
    trf6_irdr,
    trt4_sumulas,
    trt4_teses,
    trt6_teses,
    trt15_sumulas,
    tru2_sumulas,
    tru5_teses,
    tru6_teses,
    tst_orientacoes_jurisprudenciais,
    tst_precedentes_normativos,
    tst_repetitivos,
    tst_sumulas,
)
from claw_precedentes.fontes import stj_precedentes_qualificados as stj
from claw_precedentes.ligacoes import ligar_do_banco
from claw_precedentes.registro_log import configurar_log

NOME_BANCO = "claw_precedentes.db"
SAIDA_OLLAMA_FECHADO = 5
SAIDA_INTERROMPIDA = 130
OLLAMA_FECHADO = "pulada: o Ollama está fechado ou não respondeu"
SAIDA_FONTE_PULADA = 2


def _versao(_: argparse.Namespace) -> int:
    config = carregar_config()
    print(f"claw_precedentes {__version__}")
    print(f"pasta de dados: {config.pasta_dados}")
    return 0


def _preparar_banco(config: Config) -> list[str]:
    conexao = abrir_para_migracao(config.pasta_dados / NOME_BANCO)
    try:
        return aplicar(conexao)
    finally:
        conexao.close()


def _iniciar_banco(_: argparse.Namespace) -> int:
    config = carregar_config()
    caminho = config.pasta_dados / NOME_BANCO
    aplicadas = _preparar_banco(config)
    print(f"banco: {caminho}")
    print(f"migrações aplicadas agora: {len(aplicadas)}")
    for nome in aplicadas:
        print(f"  {nome}")
    return 0


def mensagem_de_acesso(erro: AcessoProibido | FalhaDeAcesso, tribunal: str = "STJ") -> str:
    """Mensagem curta, em português, para a fonte pulada por falha de acesso."""
    if isinstance(erro, AcessoBloqueado):
        return f"{tribunal} pulado: o site bloqueia acesso automático em {erro}"
    if isinstance(erro, AcessoProibido):
        return f"{tribunal} pulado: o robots.txt do site proíbe o endereço {erro}"
    if isinstance(erro, TetoDeAcessos):
        return f"{tribunal} pulado: teto de acessos da rodada ({erro})"
    return f"{tribunal} pulado: o site não respondeu como esperado ({erro})"


def _coletar_stj(args: argparse.Namespace) -> int:
    try:
        return _executar_coleta_stj(args)
    except (AcessoProibido, FalhaDeAcesso) as erro:
        print(mensagem_de_acesso(erro), file=sys.stderr)
        return SAIDA_FONTE_PULADA
    except registro.ColetaSuspensa as erro:
        print(f"coleta suspensa (brief 027): {erro}", file=sys.stderr)
        return SAIDA_FONTE_PULADA


def _executar_coleta_stj(args: argparse.Namespace) -> int:
    config = carregar_config()
    configurar_log(config)
    with cliente_da_fonte(config, stj.FONTE_ID) as cliente:
        if args.inspecionar:
            relatorio = stj.inspecionar(cliente)
            print(json.dumps(relatorio, ensure_ascii=False, indent=2))
            return 0
        _preparar_banco(config)
        conexao = abrir(config.pasta_dados / NOME_BANCO)
        try:
            resultado = stj.coletar(conexao, config.pasta_dados, cliente, args.recurso)
        finally:
            conexao.close()
    pasta = config.pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"coleta_{resultado['execucao_id']}.json"
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    contagens = resultado["contagens"]
    for chave in (
        "linhas_lidas",
        "enunciados_novos",
        "versoes_novas",
        "mudancas_situacao",
        "linhas_com_erro",
        "eventos_erro_novos",
    ):
        print(f"{chave}: {contagens.get(chave, 0)}")
    print(f"relatório: {destino}")
    print(f"log: {config.pasta_dados / 'logs' / 'claw_precedentes.log'}")
    return 0


def _coletar_stj_sumulas_pdf(args: argparse.Namespace) -> int:
    try:
        return _executar_coleta_stj_sumulas_pdf(args)
    except (AcessoProibido, FalhaDeAcesso) as erro:
        print(mensagem_de_acesso(erro), file=sys.stderr)
        return SAIDA_FONTE_PULADA
    except registro.ColetaSuspensa as erro:
        print(f"coleta suspensa (brief 027): {erro}", file=sys.stderr)
        return SAIDA_FONTE_PULADA


def _executar_coleta_stj_sumulas_pdf(args: argparse.Namespace) -> int:
    config = carregar_config()
    configurar_log(config)
    with cliente_da_fonte(config, stj_sumulas_pdf.FONTE_ID) as cliente:
        if args.inspecionar:
            relatorio = stj_sumulas_pdf.inspecionar(cliente)
            print(json.dumps(relatorio, ensure_ascii=False, indent=2))
            return 0
        _preparar_banco(config)
        conexao = abrir(config.pasta_dados / NOME_BANCO)
        try:
            resultado = stj_sumulas_pdf.coletar(conexao, config.pasta_dados, cliente)
        finally:
            conexao.close()
    pasta = config.pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"coleta_{resultado['execucao_id']}.json"
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    contagens = resultado["contagens"]
    print(f"sumulas_lidas: {contagens.get('sumulas_lidas', 0)}")
    print(f"maior_numero: {resultado['maior_numero']}")
    for chave in (
        "enunciados_novos",
        "versoes_novas",
        "mudancas_situacao",
        "saltos_novos",
        "itens_com_erro",
        "eventos_erro_novos",
    ):
        print(f"{chave}: {contagens.get(chave, 0)}")
    print(f"relatório: {destino}")
    print(f"log: {config.pasta_dados / 'logs' / 'claw_precedentes.log'}")
    return 0


FONTES_STF: dict[str, Any] = {
    stf_sumulas_vinculantes.FONTE_ID: stf_sumulas_vinculantes,
    stf_sumulas.FONTE_ID: stf_sumulas,
    stf_repercussao_geral.FONTE_ID: stf_repercussao_geral,
    stf_temas_sem_tese.FONTE_ID: stf_temas_sem_tese,
    pangea_bnp.FONTE_ID: pangea_bnp,
    tst_sumulas.FONTE_ID: tst_sumulas,
    tst_orientacoes_jurisprudenciais.FONTE_ID: tst_orientacoes_jurisprudenciais,
    tst_precedentes_normativos.FONTE_ID: tst_precedentes_normativos,
    tst_repetitivos.FONTE_ID: tst_repetitivos,
    stm_sumulas.FONTE_ID: stm_sumulas,
    tnu_sumulas.FONTE_ID: tnu_sumulas,
    tnu_temas.FONTE_ID: tnu_temas,
    tnu_questoes_ordem.FONTE_ID: tnu_questoes_ordem,
    tjsp_sumulas.FONTE_ID: tjsp_sumulas,
    tjsp_irdr.FONTE_ID: tjsp_irdr,
    tjsp_iac.FONTE_ID: tjsp_iac,
    tjsp_turma_uniformizacao.FONTE_ID: tjsp_turma_uniformizacao,
    tjrs_irdr.FONTE_ID: tjrs_irdr,
    tjmg_sumulas.FONTE_ID: tjmg_sumulas,
    tjmmg_sumulas.FONTE_ID: tjmmg_sumulas,
    tjrj_irdr.FONTE_ID: tjrj_irdr,
    tjrj_iac.FONTE_ID: tjrj_iac,
    tjpr_irdr.FONTE_ID: tjpr_irdr,
    tjsc_sumulas.FONTE_ID: tjsc_sumulas,
    tjba_sumulas.FONTE_ID: tjba_sumulas,
    tjdft_irdr.FONTE_ID: tjdft_irdr,
    tjdft_iac.FONTE_ID: tjdft_iac,
    tjdft_sumulas.FONTE_ID: tjdft_sumulas,
    tjce_sumulas.FONTE_ID: tjce_sumulas,
    tjms_sumulas.FONTE_ID: tjms_sumulas,
    tjms_irdr.FONTE_ID: tjms_irdr,
    tjms_iac.FONTE_ID: tjms_iac,
    tjpb_irdr.FONTE_ID: tjpb_irdr,
    tjam_irdr.FONTE_ID: tjam_irdr,
    tjrs_iac.FONTE_ID: tjrs_iac,
    trf4_sumulas.FONTE_ID: trf4_sumulas,
    trf4_irdr.FONTE_ID: trf4_irdr,
    trf4_iac.FONTE_ID: trf4_iac,
    trf5_irdr.FONTE_ID: trf5_irdr,
    trf2_sumulas.FONTE_ID: trf2_sumulas,
    tru2_sumulas.FONTE_ID: tru2_sumulas,
    tru5_teses.FONTE_ID: tru5_teses,
    tru6_teses.FONTE_ID: tru6_teses,
    trf5_iac.FONTE_ID: trf5_iac,
    trf6_irdr.FONTE_ID: trf6_irdr,
    trf6_iac.FONTE_ID: trf6_iac,
    trt4_sumulas.FONTE_ID: trt4_sumulas,
    trt4_teses.FONTE_ID: trt4_teses,
    trt15_sumulas.FONTE_ID: trt15_sumulas,
    trt6_teses.FONTE_ID: trt6_teses,
    **pangea_bnp_tribunais.FONTES,
}
SITE_DO_STF = (
    stf_repercussao_geral.FONTE_ID,
    stf_sumulas_vinculantes.FONTE_ID,
    stf_temas_sem_tese.FONTE_ID,
    stf_sumulas.FONTE_ID,
)
_rodada_do_stf: Rodada | None = None
"""Dividida pelas fontes do STF em ``coletar todas``: um ``robots.txt`` e um teto só."""
_rodadas_do_bnp: tuple[Rodada, Rodada] | None = None
"""Pangea/BNP em ``coletar todas``: a do STF e a dos outros tribunais, que têm teto próprio."""
CONTAGENS_STF = (
    "enunciados_novos",
    "versoes_novas",
    "mudancas_situacao",
    "saltos_novos",
    "sem_texto",
    "itens_com_erro",
    "eventos_erro_novos",
)


def _coletar_stf(args: argparse.Namespace) -> int:
    try:
        return _executar_coleta_stf(args)
    except (AcessoProibido, FalhaDeAcesso) as erro:
        tribunal = getattr(FONTES_STF[args.fonte], "TRIBUNAL", "STF")
        print(mensagem_de_acesso(erro, tribunal), file=sys.stderr)
        return SAIDA_FONTE_PULADA
    except registro.ColetaSuspensa as erro:
        print(f"coleta suspensa (brief 027): {erro}", file=sys.stderr)
        return SAIDA_FONTE_PULADA


def _entrar_na_rodada(cliente: ClienteHttp, fonte_id: str, completo: bool) -> None:
    if registro.e_reserva(fonte_id) and _rodadas_do_bnp is not None:
        cliente.rodada = _rodadas_do_bnp[fonte_id in pangea_bnp_tribunais.FONTES]
    if fonte_id not in SITE_DO_STF:
        return
    if completo:
        cliente.rodada = Rodada(tetos={})
    elif _rodada_do_stf is not None:
        cliente.rodada = _rodada_do_stf


def _reler_guardadas(fonte: Any) -> int:
    """Aplica as regras de hoje às respostas já guardadas; nenhum acesso à rede."""
    config = carregar_config()
    configurar_log(config)
    _preparar_banco(config)
    conexao = abrir(config.pasta_dados / NOME_BANCO)
    try:
        resultado: dict[str, Any] = fonte.reler_guardadas(conexao, config.pasta_dados)
    finally:
        conexao.close()
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


def _executar_coleta_stf(args: argparse.Namespace) -> int:
    fonte = FONTES_STF[args.fonte]
    if getattr(args, "guardadas", False):
        return _reler_guardadas(fonte)
    completo = bool(getattr(args, "completo", False))
    opcoes: dict[str, Any] = {"completo": True} if completo else {}
    config = carregar_config()
    configurar_log(config)
    with cliente_da_fonte(config, args.fonte) as cliente:
        _entrar_na_rodada(cliente, args.fonte, completo)
        if args.inspecionar:
            relatorio = fonte.inspecionar(cliente)
            print(json.dumps(relatorio, ensure_ascii=False, indent=2))
            return 0
        _preparar_banco(config)
        conexao = abrir(config.pasta_dados / NOME_BANCO)
        try:
            resultado: dict[str, Any] = fonte.coletar(
                conexao, config.pasta_dados, cliente, **opcoes
            )
        finally:
            conexao.close()
    pasta = config.pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"coleta_{resultado['execucao_id']}.json"
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    contagens = resultado["contagens"]
    lidos = contagens.get(
        "sumulas_lidas", contagens.get("temas_lidos", contagens.get("itens_lidos", 0))
    )
    print(f"lidos: {lidos}")
    grupos = {**resultado.get("por_orgao", {}), **resultado.get("por_especie", {})}
    for nome, grupo in grupos.items():
        print(
            f"  {nome}: lidos {grupo['lidos']}, maior {grupo['maior_numero']},"
            f" ausentes {len(grupo['ausentes'])}"
        )
    if "itens_na_lista" in contagens:
        print(f"itens_na_lista: {contagens['itens_na_lista']}")
    if resultado.get("leitura_mais_antiga"):
        print(f"leitura_mais_antiga: {resultado['leitura_mais_antiga']}")
    if "leitura" in resultado:
        print(f"leitura: {resultado['leitura']}")
        print(f"atualizacao_mais_nova: {resultado['atualizacao_mais_nova']}")
        print(f"a_conferir: {len(resultado.get('a_conferir', {}))}")
    if contagens.get("parou_no_teto"):
        print("parou no teto de acessos da rodada; o resto fica para a próxima")
    print(f"maior_numero: {resultado['maior_numero']}")
    for chave in CONTAGENS_STF:
        print(f"{chave}: {contagens.get(chave, 0)}")
    print(f"relatório: {destino}")
    print(f"log: {config.pasta_dados / 'logs' / 'claw_precedentes.log'}")
    return 0


def _coletar_planilha_do_stf(args: argparse.Namespace) -> int:
    """Lê a planilha entregue pelo dono; sem arquivo novo, não é falha."""
    config = carregar_config()
    configurar_log(config)
    caminho = args.arquivo or stf_planilha_rg.arquivo_mais_novo(config.pasta_dados)
    if caminho is None:
        print(f"nenhuma planilha em {config.pasta_dados / stf_planilha_rg.PASTA_ENTRADA}: pulado")
        return 0
    if not caminho.is_file():
        print(f"arquivo não encontrado: {caminho}", file=sys.stderr)
        return 1
    _preparar_banco(config)
    conexao = abrir(config.pasta_dados / NOME_BANCO)
    try:
        if stf_planilha_rg.ja_lida(conexao, caminho):
            print(f"planilha já lida, nada a gravar: {caminho.name}")
            return 0
        resultado = stf_planilha_rg.coletar(conexao, config.pasta_dados, caminho)
    except stf_planilha_rg.FonteInvalida as erro:
        print(f"planilha recusada, nada foi gravado: {erro}", file=sys.stderr)
        return 1
    finally:
        conexao.close()
    pasta = config.pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"coleta_{resultado['execucao_id']}.json"
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"planilha: {caminho.name}, exportada em {resultado['exportada_em']}")
    for chave, valor in sorted(resultado["contagens"].items()):
        print(f"{chave}: {valor}")
    for lista, numeros in sorted(resultado["listas"].items()):
        print(f"{lista}: {', '.join(map(str, numeros))}")
    print(f"relatório: {destino}")
    return 0


def _ligar_temas(args: argparse.Namespace) -> int:
    """Grava as ligações que o banco já permite, sem rede."""
    config = carregar_config()
    configurar_log(config)
    _preparar_banco(config)
    conexao = abrir(config.pasta_dados / NOME_BANCO)
    try:
        modulo, fonte = "ligacao", "temas-relacionados"
        exec_id = execucao.iniciar(conexao, modulo, fonte)
        novos = ligar_do_banco(conexao, exec_id)
        conexao.commit()
        execucao.concluir(conexao, exec_id, modulo, fonte, {"ligacoes_novas": len(novos)})
    finally:
        conexao.close()
    print(f"ligacoes_novas: {len(novos)}")
    return 0


def _reconverter_situacao(args: argparse.Namespace) -> int:
    config = carregar_config()
    configurar_log(config)
    _preparar_banco(config)
    conexao = abrir(config.pasta_dados / NOME_BANCO)
    try:
        modulo, fonte = "reconversao", f"situacao-{args.tribunal}"
        exec_id = execucao.iniciar(conexao, modulo, fonte)
        alterados = registro.reconverter_situacoes(conexao, args.tribunal, exec_id)
        conexao.commit()
        execucao.concluir(conexao, exec_id, modulo, fonte, {"mudancas_situacao": len(alterados)})
    finally:
        conexao.close()
    print(f"execução: {exec_id}")
    print(f"mudancas_situacao: {len(alterados)}")
    for external_id in alterados:
        print(f"  {external_id}")
    return 0


def _marcar_erro_extracao(args: argparse.Namespace) -> int:
    config = carregar_config()
    configurar_log(config)
    _preparar_banco(config)
    conexao = abrir(config.pasta_dados / NOME_BANCO)
    try:
        modulo, fonte = "revisao", "erro-de-extracao"
        exec_id = execucao.iniciar(conexao, modulo, fonte)
        gravou = registro.marcar_erro_de_extracao(
            conexao, args.versao_errada, args.versao_correta, exec_id
        )
        conexao.commit()
        execucao.concluir(conexao, exec_id, modulo, fonte, {"eventos_novos": int(gravou)})
    finally:
        conexao.close()
    print(f"versão {args.versao_errada}: {'marcada' if gravou else 'já estava marcada'}")
    return 0


def _coletar_pangea(args: argparse.Namespace) -> int:
    config_pangea = pangea.ConfigPangea(args.orgao.upper(), args.especie.upper())
    config = carregar_config()
    configurar_log(config)
    try:
        with cliente_da_fonte(config, config_pangea.fonte_id) as cliente:
            if args.inspecionar:
                relatorio = pangea.inspecionar(cliente, config_pangea)
                print(json.dumps(relatorio, ensure_ascii=False, indent=2))
                return 0
            _preparar_banco(config)
            conexao = abrir(config.pasta_dados / NOME_BANCO)
            try:
                resultado = pangea.coletar(conexao, config.pasta_dados, cliente, config_pangea)
            finally:
                conexao.close()
    except (AcessoProibido, FalhaDeAcesso) as erro:
        print(mensagem_de_acesso(erro, config_pangea.tribunal), file=sys.stderr)
        return SAIDA_FONTE_PULADA
    except registro.ColetaSuspensa as erro:
        print(f"coleta suspensa (brief 027): {erro}", file=sys.stderr)
        return SAIDA_FONTE_PULADA
    pasta = config.pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"coleta_{resultado['execucao_id']}.json"
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for chave, valor in sorted(resultado["contagens"].items()):
        print(f"{chave}: {valor}")
    print(f"divergencias: {len(resultado['divergencias'])}")
    print(f"relatório: {destino}")
    return 0


def _situacao(args: argparse.Namespace) -> int:
    from datetime import UTC, datetime

    from claw_precedentes import situacao

    config = carregar_config()
    banco = config.pasta_dados / NOME_BANCO
    if not banco.exists():
        print(f"banco não encontrado: {banco}", file=sys.stderr)
        return 1
    conexao = situacao.abrir_leitura(banco)
    try:
        dados = situacao.situacao(conexao)
    finally:
        conexao.close()
    pasta = config.pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"situacao_{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.json"
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for linha in situacao.resumo(dados):
        print(linha)
    print(f"relatório: {destino}")
    return 0


def _exportar(args: argparse.Namespace) -> int:
    from claw_precedentes import exportacao

    if args.se_mudou and args.destino != "canonico":
        print("--se-mudou só vale para a exportação canônica", file=sys.stderr)
        return 2
    config = carregar_config()
    configurar_log(config)
    banco = config.pasta_dados / NOME_BANCO
    if not banco.exists():
        print(f"banco não encontrado: {banco}", file=sys.stderr)
        return 1
    conexao = abrir(banco)
    try:
        if args.destino == "canonico":
            resultado = exportacao.exportar_canonico(
                conexao, config.pasta_dados, se_mudou=args.se_mudou
            )
        else:
            resultado = exportacao.exportar_pandora(conexao, config.pasta_dados)
    except exportacao.ExportacaoRecusada as erro:
        print(f"exportação recusada: {erro}", file=sys.stderr)
        return 2
    finally:
        conexao.close()
    if not resultado.mudou:
        print(f"sem mudança desde {resultado.caminho}")
        return 0
    print(f"exportação: {resultado.caminho}")
    print(json.dumps(resultado.contagens, ensure_ascii=False, indent=1, sort_keys=True))
    return 0


def _pares_do_relatorio(caminho: Path) -> list[tuple[str, int]]:
    itens = json.loads(caminho.read_text(encoding="utf-8"))["itens"]
    return [(str(i["external_id"]), int(i["versao_id"])) for i in itens]


def _encerrar(sinal: int, quadro: object) -> None:
    raise KeyboardInterrupt


def _classificar(args: argparse.Namespace) -> int:
    """Classifica; Ctrl+C e o encerramento do programa gravam o fim e devolvem a vez."""
    if args.do_relatorio and args.alcance != "amostra":
        print("--do-relatorio só vale para a amostra", file=sys.stderr)
        return 2
    if args.maximo is not None and args.maximo < 1:
        print("--maximo deve ser 1 ou mais", file=sys.stderr)
        return 2
    config = carregar_config()
    configurar_log(config)
    _preparar_banco(config)
    if args.alcance == "revalidar":
        return _revalidar(config)
    return _ate_o_sinal(lambda: _executar_classificacao(args, config))


def _ate_o_sinal(comando: Callable[[], int]) -> int:
    """Roda o comando; o pedido de encerramento do sistema vira ``KeyboardInterrupt``."""
    import signal

    # sinal que já vinha ignorado (nohup) continua ignorado
    sinais = [s for s in (signal.SIGTERM, signal.SIGHUP) if signal.getsignal(s) != signal.SIG_IGN]
    anteriores = {s: signal.signal(s, _encerrar) for s in sinais}
    try:
        return comando()
    finally:
        for sinal, anterior in anteriores.items():
            signal.signal(sinal, anterior)


def _revalidar(config: Config) -> int:
    """Reaproveita respostas guardadas; não chama a IA nem pede a vez."""
    from claw_precedentes import classificacao, ia
    from claw_precedentes.ia.ollama import ProvedorOllama

    # só o nome do modelo: nenhuma chamada é feita
    provedor = ProvedorOllama(ia.MODELO_IA, ia.DIGEST_IA, ia.PORTA_IA, ia.NUM_CTX_IA)
    provedor.fechar()
    conexao = abrir(config.pasta_dados / NOME_BANCO)
    try:
        exec_id = execucao.iniciar(conexao, "classificacao", "revalidar")
        try:
            todos = classificacao.alvos(conexao, config.pasta_dados)
            contagens = classificacao.revalidar(conexao, provedor.identificador, todos, exec_id)
        except Exception as erro:
            execucao.falhar(conexao, exec_id, "classificacao", "revalidar", {}, repr(erro))
            raise
        execucao.concluir(conexao, exec_id, "classificacao", "revalidar", contagens)
    finally:
        conexao.close()
    print(json.dumps(contagens, ensure_ascii=False))
    return 0


def _verificar(args: argparse.Namespace) -> int:
    """Verifica; Ctrl+C e o encerramento do programa gravam o fim e devolvem a vez."""
    config = carregar_config()
    configurar_log(config)
    _preparar_banco(config)
    return _ate_o_sinal(lambda: _executar_verificacao(args, config))


def _executar_verificacao(args: argparse.Namespace, config: Config) -> int:
    """Confere o acervo por boletins, sem IA, e procura em notícias a tese que falta."""
    import httpx

    from claw_precedentes import ia, verificacao
    from claw_precedentes.ia.ollama import ModeloDiferente, ProvedorOllama
    from claw_precedentes.ia.porteiro_cliente import vez_do_modelo
    from claw_precedentes.verificacao import rodada

    com_boletins = verificacao.BOLETINS_LIGADOS or not args.da_rodada
    com_noticias = verificacao.NOTICIAS_LIGADAS or args.noticias
    if not (com_boletins or com_noticias):
        print("verificação desligada na rodada")
        return 0
    alcance = "alvos" if args.so else "acervo"
    provedor = ProvedorOllama(
        ia.MODELO_IA, ia.DIGEST_IA, ia.PORTA_IA, ia.NUM_CTX_IA, num_predict=2048
    )
    conexao = abrir(config.pasta_dados / NOME_BANCO)
    exec_id = execucao.iniciar(conexao, verificacao.MODULO, alcance)

    def falhou(erro: str, codigo: int) -> int:
        execucao.falhar(conexao, exec_id, verificacao.MODULO, alcance, {}, erro)
        print(f"verificação parada: {erro}", file=sys.stderr)
        return codigo

    opcoes = rodada.Opcoes(
        frozenset(args.so or ()),
        args.listas_do_conjur,
        args.boletins,
        args.minutos,
        com_boletins=com_boletins,
        com_noticias=com_noticias,
    )
    try:
        try:
            if com_noticias:
                provedor.conferir_modelo()
        except httpx.HTTPError as erro:
            return falhou(f"{OLLAMA_FECHADO} ({type(erro).__name__})", SAIDA_OLLAMA_FECHADO)
        except ModeloDiferente as erro:
            return falhou(str(erro), 2)
        with rodada.cliente_sem_guardar(config) as cliente:
            resumo = rodada.verificar(
                conexao,
                config.pasta_dados,
                cliente,
                provedor if com_noticias else None,
                exec_id,
                lambda: vez_do_modelo(ia.MODELO_IA, porta=ia.PORTA_IA, projeto=ia.PROJETO),
                opcoes,
            )
        execucao.concluir(conexao, exec_id, verificacao.MODULO, alcance, resumo.dados())
    except httpx.HTTPError as erro:
        return falhou(f"o Ollama falhou no meio ({erro!r})", 2)
    except KeyboardInterrupt:
        execucao.interromper(conexao, exec_id, verificacao.MODULO, alcance, {})
        return SAIDA_INTERROMPIDA
    except Exception as erro:
        execucao.falhar(conexao, exec_id, verificacao.MODULO, alcance, {}, repr(erro))
        raise
    finally:
        provedor.fechar()
        conexao.close()
    print(json.dumps(resumo.dados(), ensure_ascii=False))
    return 0


def _executar_classificacao(args: argparse.Namespace, config: Config) -> int:
    import httpx

    from claw_precedentes import classificacao, ia
    from claw_precedentes.ia.ollama import ModeloDiferente, ProvedorOllama
    from claw_precedentes.ia.porteiro_cliente import vez_do_modelo

    do_acervo = args.alcance == "acervo"
    provedor = ProvedorOllama(ia.MODELO_IA, ia.DIGEST_IA, ia.PORTA_IA, ia.NUM_CTX_IA)
    modelo = provedor.identificador
    conexao = abrir(config.pasta_dados / NOME_BANCO)
    primeira, segunda = classificacao.Rodada(), classificacao.Rodada()
    contagens: dict[str, Any] = {}
    exec_id = execucao.iniciar(conexao, "classificacao", args.alcance)

    def falhou(erro: str, codigo: int) -> int:
        execucao.falhar(conexao, exec_id, "classificacao", args.alcance, contagens, erro)
        print(f"classificação parada: {erro}", file=sys.stderr)
        return codigo

    def rodar(fila: list[classificacao.Alvo], rodada: classificacao.Rodada, **opcoes: Any) -> None:
        classificacao.classificar_fila(
            conexao,
            provedor,
            fila,
            exec_id,
            lambda: vez_do_modelo(ia.MODELO_IA, porta=ia.PORTA_IA, projeto=ia.PROJETO),
            espera=espera,
            rodada=rodada,
            **opcoes,
        )

    def contar() -> None:
        contagens.update(primeira.contagens())
        contagens["faltam"] = len(fila) - len(primeira.respostas)
        if do_acervo:
            contagens["segunda_tentativa"] = segunda.contagens()
            pendentes = classificacao.recusadas(conexao, modelo)
            contagens["faltam_na_segunda"] = sum(a.versao_id in pendentes for a in escolhidos)

    fila: list[classificacao.Alvo] = []
    escolhidos: list[classificacao.Alvo] = []
    espera = None
    if do_acervo:
        espera = classificacao.Espera(
            config.classificacao_espera_min * 60, config.classificacao_limite_horas * 3600
        )
    try:
        try:
            provedor.conferir_modelo()
        except httpx.HTTPError as erro:
            return falhou(f"{OLLAMA_FECHADO} ({type(erro).__name__})", SAIDA_OLLAMA_FECHADO)
        except ModeloDiferente as erro:
            return falhou(str(erro), 2)
        if args.do_relatorio:
            pares = _pares_do_relatorio(Path(args.do_relatorio))
            escolhidos = classificacao.alvos_dos_pares(conexao, config.pasta_dados, pares)
        else:
            escolhidos = classificacao.alvos(conexao, config.pasta_dados)
            if args.alcance == "amostra":
                escolhidos = classificacao.amostra(escolhidos, args.tamanho)
        feitos = classificacao.feitos(conexao, modelo, classificacao.PROMPT_VERSAO)
        fila = [a for a in escolhidos if a.versao_id not in feitos]
        contagens["alvos"] = len(escolhidos)
        contagens["ja_feitos"] = len(escolhidos) - len(fila)
        limite = len(escolhidos) * 2 if args.maximo is None else args.maximo
        try:
            rodar(fila[:limite], primeira, com_freio=do_acervo)
            if do_acervo and not primeira.freada and len(primeira.respostas) == len(fila):
                recusas = classificacao.recusadas(conexao, modelo)
                de_novo = [a for a in escolhidos if a.versao_id in recusas]
                rodar(de_novo[: limite - len(fila)], segunda, recusas=recusas)
        except httpx.HTTPError as erro:
            contar()
            return falhou(f"o Ollama falhou no meio ({erro!r})", 2)
        contar()
        sem_vez = primeira.sem_vez or segunda.sem_vez
        if sem_vez is not None:
            contagens["sem_a_vez"] = str(sem_vez)
        if primeira.freada:
            contagens["freada"] = True
        execucao.concluir(conexao, exec_id, "classificacao", args.alcance, contagens)
    except KeyboardInterrupt:
        conexao.rollback()
        contar()
        execucao.interromper(conexao, exec_id, "classificacao", args.alcance, contagens)
        print(f"INTERROMPIDA: {json.dumps(contagens, ensure_ascii=False)}", file=sys.stderr)
        return SAIDA_INTERROMPIDA
    finally:
        provedor.fechar()
        conexao.close()
    destino = _relatorio_da_classificacao(args, config, contagens, primeira, segunda)
    print(json.dumps(contagens, ensure_ascii=False))
    print(f"relatório: {destino}")
    if primeira.freada:
        print(
            f"PAROU: mais de {classificacao.FREIO_REJEITADAS:.0%} das primeiras"
            f" {classificacao.FREIO_ITENS} respostas foram rejeitadas;"
            f" faltam: {contagens['faltam']}",
            file=sys.stderr,
        )
        return 4
    if sem_vez is not None:
        feitas = len(primeira.respostas) + len(segunda.respostas)
        print(
            f"SEM A VEZ: {sem_vez}; feitos: {feitas}; faltam: {contagens['faltam']};"
            f" para continuar: {_comando_para_continuar(args)}",
            file=sys.stderr,
        )
        return ia.CODIGO_SEM_A_VEZ
    return 0


def _comando_para_continuar(args: argparse.Namespace) -> str:
    import shlex

    comando = ["uv", "run", "python", "-m", "claw_precedentes.cli", "classificar", args.alcance]
    if args.do_relatorio:
        comando += ["--do-relatorio", args.do_relatorio]
    elif args.alcance == "amostra":
        comando += ["--tamanho", str(args.tamanho)]
    if args.maximo is not None:
        comando += ["--maximo", str(args.maximo)]
    return shlex.join(comando)


def _relatorio_da_classificacao(
    args: argparse.Namespace, config: Config, contagens: dict[str, Any], *rodadas: Any
) -> Path:
    from datetime import UTC, datetime

    itens = [
        {
            "external_id": alvo.external_id,
            "versao_id": alvo.versao_id,
            "legal_category_1": resposta.categoria_1 if resposta else None,
            "legal_category_2": resposta.categorias_2 if resposta else None,
            "confianca": resposta.confianca if resposta else None,
            "trecho": resposta.trecho if resposta else None,
            "texto": alvo.texto[:600],
        }
        for rodada in rodadas
        for alvo, resposta in rodada.respostas
    ]
    pasta = config.pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    destino = pasta / f"classificacao_{args.alcance}_{carimbo}.json"
    destino.write_text(
        json.dumps({"contagens": contagens, "itens": itens}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return destino


def _fontes_da_rodada() -> list[str]:
    """``fonte_id`` de cada item de ``ORDEM_TODAS``."""
    nomes = []
    for nome in ORDEM_TODAS:
        if nome.startswith("pangea:"):
            _, orgao, especie = nome.split(":")
            nome = pangea.ConfigPangea(orgao, especie).fonte_id
        nomes.append(nome)
    return nomes


def _qualidade(args: argparse.Namespace) -> int:
    from datetime import UTC, datetime

    from claw_precedentes import ia, qualidade, situacao
    from claw_precedentes.ia.ollama import ProvedorOllama

    config = carregar_config()
    banco = config.pasta_dados / NOME_BANCO
    if not banco.exists():
        print(f"banco não encontrado: {banco}", file=sys.stderr)
        return 1
    # só o nome do modelo: nenhuma chamada é feita
    provedor = ProvedorOllama(ia.MODELO_IA, ia.DIGEST_IA, ia.PORTA_IA, ia.NUM_CTX_IA)
    provedor.fechar()
    conexao = situacao.abrir_leitura(banco)
    try:
        conexao.execute("BEGIN")  # o relatório inteiro vê o mesmo momento do banco
        dados = qualidade.medir(
            conexao,
            config.pasta_dados,
            provedor.identificador,
            _fontes_da_rodada(),
            datetime.now(UTC),
            passos_com_falha=args.passo_com_falha,
        )
    finally:
        conexao.close()
    destino = qualidade.gravar(dados, config.pasta_dados)
    print(qualidade.primeira_linha(dados))
    print(f"relatório: {destino}")
    return 0


def _copia_seguranca(args: argparse.Namespace) -> int:
    from claw_precedentes import copia

    config = carregar_config()
    try:
        saida = copia.copiar(config.pasta_dados, config.destino_copia)
    except copia.CopiaRecusada as erro:
        print(f"cópia recusada: {erro}", file=sys.stderr)
        return 2
    print(f"cópia: {saida}")
    return 0


def _restaurar_copia(args: argparse.Namespace) -> int:
    from pathlib import Path

    from claw_precedentes import copia

    config = carregar_config()
    try:
        resultado = copia.restaurar(Path(args.arquivo), Path(args.pasta), config.pasta_dados)
    except copia.CopiaRecusada as erro:
        print(f"restauração recusada: {erro}", file=sys.stderr)
        return 2
    print(f"pasta: {resultado.pasta}")
    print(f"arquivos conferidos: {resultado.arquivos}")
    print(f"integrity_check: {resultado.integridade}")
    print(f"contagens: {json.dumps(resultado.contagens, ensure_ascii=False)}")
    for problema in resultado.problemas:
        print(f"PROBLEMA: {problema}")
    print("restauração conferida" if resultado.ok else "restauração com problemas")
    return 0 if resultado.ok else 1


ORDEM_TODAS: tuple[str, ...] = (
    "stf-repercussao-geral",
    "stf-sumulas-vinculantes",
    "stf-temas-sem-tese",
    "stf-sumulas",
    "pangea-bnp-stf-rg",
    *pangea_bnp_tribunais.FONTES,
    "stf-planilha-rg",
    "stj-precedentes-qualificados",
    "stj-sumulas-pdf",
    "tst-sumulas",
    "tst-ojs",
    "tst-precedentes-normativos",
    "tst-repetitivos",
    "stm-sumulas",
    "tnu-sumulas",
    "tnu-temas",
    "tnu-questoes-ordem",
    "tjsp-sumulas",
    "tjsp-irdr",
    "tjsp-iac",
    "tjsp-turma-uniformizacao",
    "trf4-sumulas",
    "trf4-irdr",
    "trf4-iac",
    "trt4-sumulas",
    "trt4-teses",
    "trt15-sumulas",
    "pangea:TRT1:SUM",
    "pangea:TRT1:TJP",
    "pangea:TRT1:IRDR",
    "pangea:TRT1:IAC",
    "pangea:TRT2:SUM",
    "pangea:TRT2:TJP",
    "pangea:TRT2:IRDR",
    "pangea:TRT2:IAC",
    "pangea:TRT3:SUM",
    "pangea:TRT3:TJP",
    "pangea:TRT3:IRDR",
    "pangea:TRT3:IAC",
    "pangea:TRT4:IRDR",
    "pangea:TRT4:IAC",
    "pangea:TRT4:SUM",
    "pangea:TRT4:TJP",
    "pangea:TRT15:TJP",
    "pangea:TRT15:IRDR",
    "pangea:TRT15:IAC",
    "pangea:TRT15:SUM",
    "tjrj-irdr",
    "tjrj-iac",
    "tjmg-sumulas",
    "tjrs-irdr",
    "tjrs-iac",
    "tjpr-irdr",
    "trf6-irdr",
    "trf6-iac",
    "trf5-irdr",
    "trf5-iac",
    "trf2-sumulas",
    "tru2-sumulas",
    "tru5-teses",
    "tru6-teses",
    "tjsc-sumulas",
    "tjba-sumulas",
    "tjdft-irdr",
    "tjdft-iac",
    "tjdft-sumulas",
    "tjce-sumulas",
    "tjms-sumulas",
    "tjms-irdr",
    "tjms-iac",
    "pangea:TRT9:SUM",
    "pangea:TRT9:TJP",
    "pangea:TRT9:IRDR",
    "pangea:TRT9:IAC",
    "pangea:TRT5:SUM",
    "pangea:TRT5:IRDR",
    "pangea:TRT5:IAC",
    "pangea:TRT12:SUM",
    "pangea:TRT12:IRDR",
    "pangea:TRT12:IAC",
    "pangea:TRT6:IRDR",
    "pangea:TRT18:SUM",
    "pangea:TRT18:TJP",
    "pangea:TRT18:IRDR",
    "pangea:TRT18:IAC",
    "pangea:TRT10:SUM",
    "pangea:TRT10:IRDR",
    "pangea:TRT10:IAC",
    "pangea:TRT7:SUM",
    "pangea:TRT7:TJP",
    "pangea:TRT7:IRDR",
    "pangea:TRT7:IAC",
    "pangea:TRT8:SUM",
    "pangea:TRT8:IRDR",
    "pangea:TRT8:IAC",
    "trt6-teses",
    "tjpb-irdr",
    "tjam-irdr",
    "tjmmg-sumulas",
    "pangea:TRT11:SUM",
    "pangea:TRT11:TJP",
    "pangea:TRT11:IRDR",
    "pangea:TRT11:IAC",
    "pangea:TRT14:SUM",
    "pangea:TRT14:TJP",
    "pangea:TRT14:IRDR",
    "pangea:TRT17:SUM",
    "pangea:TRT19:SUM",
    "pangea:TRT19:TJP",
    "pangea:TRT19:IRDR",
    "pangea:TRT19:IAC",
    "pangea:TRT20:IRDR",
    "pangea:TRT21:SUM",
    "pangea:TRT21:IRDR",
    "pangea:TRT21:IAC",
    "pangea:TRT23:SUM",
    "pangea:TRT23:TJP",
    "pangea:TRT23:IRDR",
    "pangea:TRT23:IAC",
    "pangea:TRT24:SUM",
    "pangea:TRT24:IRDR",
    "pangea:TRT24:IAC",
)
FORA_DE_TODAS: dict[str, str] = {}


def _argumentos_de(nome: str) -> list[str]:
    if nome.startswith("pangea:"):
        _, orgao, especie = nome.split(":")
        return ["coletar-pangea", orgao, especie]
    return ["coletar", nome]


def _coletar_todas(args: argparse.Namespace) -> int:
    import time
    from datetime import UTC, datetime

    global _rodada_do_stf, _rodadas_do_bnp
    config = carregar_config()
    configurar_log(config)
    _rodada_do_stf, do_stf_no_bnp = Rodada(), Rodada()
    _rodadas_do_bnp = (do_stf_no_bnp, pangea_bnp_tribunais.rodada_dos_tribunais(do_stf_no_bnp))
    inicio = time.monotonic()
    inicio_utc = datetime.now(UTC)
    resultados: list[dict[str, Any]] = []
    for nome in ORDEM_TODAS:
        comeco = time.monotonic()
        erro: str | None = None
        try:
            codigo = main(_argumentos_de(nome))
        except (Exception, SystemExit) as falha:  # a falha de uma fonte não para as outras
            codigo, erro = 1, f"{type(falha).__name__}: {falha}"
        resultados.append(
            {
                "fonte": nome,
                "codigo": codigo,
                "segundos": round(time.monotonic() - comeco, 1),
                "erro": erro,
            }
        )
    acessos_stf = sum(_rodada_do_stf.acessos.values())
    acessos_bnp = [sum(rodada.acessos.values()) for rodada in _rodadas_do_bnp]
    _rodada_do_stf = _rodadas_do_bnp = None
    resumo = {
        "acessos_ao_stf": acessos_stf,
        "acessos_ao_pangea_bnp": {"stf": acessos_bnp[0], "outros_tribunais": acessos_bnp[1]},
        "inicio": inicio_utc.isoformat(timespec="seconds"),
        "fim": datetime.now(UTC).isoformat(timespec="seconds"),
        "segundos_total": round(time.monotonic() - inicio, 1),
        "fora": FORA_DE_TODAS,
        "fontes": resultados,
    }
    pasta = config.pasta_dados / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"coletar_todas_{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.json"
    destino.write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    falhas = [r for r in resultados if r["codigo"] != 0]
    print(f"fontes: {len(resultados)}; com falha ou puladas: {len(falhas)}")
    for r in falhas:
        print(f"  {r['fonte']}: código {r['codigo']} {r['erro'] or ''}")
    print(f"tempo total: {resumo['segundos_total']} s")
    print(f"relatório: {destino}")
    return 0


def montar_parser() -> argparse.ArgumentParser:
    """Monta o parser com os subcomandos disponíveis."""
    parser = argparse.ArgumentParser(prog="claw_precedentes")
    sub = parser.add_subparsers(dest="comando", required=True)
    p_versao = sub.add_parser("versao", help="mostra a versão e a pasta de dados")
    p_versao.set_defaults(funcao=_versao)
    p_banco = sub.add_parser("iniciar-banco", help="cria o banco e aplica as migrações")
    p_banco.set_defaults(funcao=_iniciar_banco)
    p_reconv = sub.add_parser(
        "reconverter-situacao",
        help="grava MUDANCA_SITUACAO onde a tabela de conversão atual mudou a situação convertida",
    )
    p_reconv.add_argument("tribunal", help="court_name, por exemplo TST")
    p_reconv.set_defaults(funcao=_reconverter_situacao)
    p_ligar = sub.add_parser(
        "ligar-temas", help="grava as ligações entre temas do STJ e do STF que o banco já permite"
    )
    p_ligar.set_defaults(funcao=_ligar_temas)
    p_erro = sub.add_parser(
        "marcar-erro-extracao",
        help="grava REVISAO_HUMANA 'erro de extração corrigido' numa versão errada",
    )
    p_erro.add_argument("versao_errada", type=int, help="id da versão errada")
    p_erro.add_argument("versao_correta", type=int, help="id da versão que a corrige")
    p_erro.set_defaults(funcao=_marcar_erro_extracao)
    p_pangea = sub.add_parser(
        "coletar-pangea", help="coleta um órgão e uma espécie pelo Pangea do TRT4"
    )
    p_pangea.add_argument("orgao", help="órgão no Pangea, por exemplo TRT2")
    p_pangea.add_argument("especie", choices=sorted(pangea.ESPECIES), help="espécie no Pangea")
    p_pangea.add_argument("--inspecionar", action="store_true", help="só lê, sem gravar")
    p_pangea.set_defaults(funcao=_coletar_pangea)
    p_situacao = sub.add_parser("situacao", help="mostra a situação do banco (só leitura)")
    p_situacao.set_defaults(funcao=_situacao)
    p_exportar = sub.add_parser("exportar", help="gera exportação (só lê o banco)")
    p_exportar.add_argument("destino", choices=["canonico", "pandora-96"])
    p_exportar.add_argument(
        "--se-mudou",
        action="store_true",
        help="só gera o arquivo canônico se o conteúdo mudou desde a última entrega",
    )
    p_exportar.set_defaults(funcao=_exportar)
    p_classificar = sub.add_parser(
        "classificar", help="classifica por IA local, com a vez na fila de memória do porteiro"
    )
    p_classificar.add_argument(
        "alcance",
        choices=["amostra", "acervo", "revalidar"],
        help="revalidar reaproveita respostas guardadas, sem chamar a IA",
    )
    p_classificar.add_argument("--tamanho", type=int, default=50)
    p_classificar.add_argument(
        "--do-relatorio",
        metavar="ARQUIVO",
        help="repete a amostra de um relatório anterior, com as mesmas versões de texto",
    )
    p_classificar.add_argument(
        "--maximo", type=int, metavar="N", help="responde no máximo N textos (teste pontual)"
    )
    p_classificar.set_defaults(funcao=_classificar)
    p_verificar = sub.add_parser(
        "verificar", help="confere o acervo por boletins de tribunais e notícias"
    )
    p_verificar.add_argument(
        "--so", action="append", metavar="ENUNCIADO", help="só este external_id (pode repetir)"
    )
    p_verificar.add_argument(
        "--listas-do-conjur", type=int, default=3, help="arquivos do mapa do site a ler"
    )
    p_verificar.add_argument("--boletins", type=int, default=2, help="boletins mais novos a ler")
    p_verificar.add_argument("--minutos", type=float, default=30, help="teto de minutos de IA")
    p_verificar.add_argument(
        "--da-rodada", action="store_true", help="só o que está ligado na rodada"
    )
    p_verificar.add_argument(
        "--noticias",
        action="store_true",
        help="teste: procura também em notícias, com a IA local; não passou na medição",
    )
    p_verificar.set_defaults(funcao=_verificar)
    p_qualidade = sub.add_parser("qualidade", help="relatório de qualidade (só lê o banco)")
    p_qualidade.add_argument(
        "--passo-com-falha",
        action="append",
        default=[],
        metavar="PASSO",
        help="passo da rodada semanal que falhou; vira ponto de atenção (pode repetir)",
    )
    p_qualidade.set_defaults(funcao=_qualidade)
    p_copia = sub.add_parser("copia-seguranca", help="copia banco, capturas e textos")
    p_copia.set_defaults(funcao=_copia_seguranca)
    p_restaurar = sub.add_parser(
        "restaurar-copia", help="restaura uma cópia numa pasta nova e confere tudo"
    )
    p_restaurar.add_argument("arquivo", help="arquivo .tar.gz da cópia")
    p_restaurar.add_argument("pasta", help="pasta nova ou vazia, fora de dados/")
    p_restaurar.set_defaults(funcao=_restaurar_copia)
    p_coletar = sub.add_parser("coletar", help="coleta uma fonte")
    fontes = p_coletar.add_subparsers(dest="fonte", required=True)
    p_stj = fontes.add_parser(stj.FONTE_ID, help="STJ dados abertos: precedentes qualificados")
    p_stj.add_argument("--recurso", help="id do recurso Temas.csv (padrão: o mais recente)")
    p_stj.add_argument(
        "--inspecionar",
        action="store_true",
        help="só compara os Temas.csv disponíveis, sem gravar no banco",
    )
    p_stj.set_defaults(funcao=_coletar_stj)
    p_sumulas = fontes.add_parser(
        stj_sumulas_pdf.FONTE_ID, help="STJ: súmulas pelo PDF oficial de enunciados"
    )
    p_sumulas.add_argument(
        "--inspecionar",
        action="store_true",
        help="só lê o PDF e mostra estrutura, total e exemplos, sem gravar no banco",
    )
    p_sumulas.set_defaults(funcao=_coletar_stj_sumulas_pdf)
    p_todas = fontes.add_parser("todas", help="todas as fontes, em sequência e isoladas")
    p_todas.set_defaults(funcao=_coletar_todas)
    ajudas = {
        stf_sumulas_vinculantes.FONTE_ID: "STF: súmulas vinculantes pela página oficial",
        stf_sumulas.FONTE_ID: "STF: súmulas pela página oficial",
        stf_repercussao_geral.FONTE_ID: "STF: teses de repercussão geral (JSON oficial)",
        stf_temas_sem_tese.FONTE_ID: "STF: temas de RG sem tese (página de cada tema)",
        pangea_bnp.FONTE_ID: "STF: temas de RG pela consulta pública do Pangea/BNP, do CNJ",
        tst_sumulas.FONTE_ID: "TST: súmulas pelo Livro de Súmulas, OJs e PNs (RTF)",
        tst_orientacoes_jurisprudenciais.FONTE_ID: "TST: OJs por órgão pelo Livro (RTF)",
        tst_precedentes_normativos.FONTE_ID: "TST: precedentes normativos pelo Livro (RTF)",
        tst_repetitivos.FONTE_ID: "TST: IRR, IAC e IRDR pelas tabelas oficiais",
        stm_sumulas.FONTE_ID: "STM: súmulas pela página oficial",
        tnu_sumulas.FONTE_ID: "TNU: súmulas pela lista e pela página de cada súmula (CJF)",
        tnu_temas.FONTE_ID: "TNU: temas representativos pela coleção oficial (CJF)",
        tnu_questoes_ordem.FONTE_ID: "TNU: questões de ordem pela lista oficial (CJF)",
        tjsp_sumulas.FONTE_ID: "TJSP: súmulas pelo PDF oficial",
        tjsp_irdr.FONTE_ID: "TJSP: IRDR pela lista e páginas do NUGEPNAC",
        tjsp_iac.FONTE_ID: "TJSP: IAC pela lista e páginas do NUGEPNAC",
        tjsp_turma_uniformizacao.FONTE_ID: "TJSP: súmulas da Turma de Uniformização (PDF)",
        tjrs_irdr.FONTE_ID: "TJRS: IRDR pela página de temas admitidos",
        tjrs_iac.FONTE_ID: "TJRS: IAC pela página de temas admitidos",
        tjmg_sumulas.FONTE_ID: "TJMG: súmulas pelo PDF oficial com todos os enunciados",
        tjrj_irdr.FONTE_ID: "TJRJ: IRDR pela API do Portal do Conhecimento",
        tjrj_iac.FONTE_ID: "TJRJ: IAC pela API do Portal do Conhecimento",
        tjpr_irdr.FONTE_ID: "TJPR: IRDR pela página de IRDRs admitidos (regra tjpr_v1)",
        tjsc_sumulas.FONTE_ID: "TJSC: súmulas pela tabela da página oficial",
        tjba_sumulas.FONTE_ID: "TJBA: súmulas pela página do NUGEPNAC",
        tjdft_irdr.FONTE_ID: "TJDFT: IRDR admitidos pela página do NUGEPNAC (regra tjdft_v1)",
        tjdft_iac.FONTE_ID: "TJDFT: IAC admitidos pela página do NUGEPNAC (regra tjdft_v1)",
        tjdft_sumulas.FONTE_ID: "TJDFT: súmulas pela página oficial",
        tjce_sumulas.FONTE_ID: "TJCE: súmulas pelo PDF oficial comentado (regra tjce_v1)",
        tjms_sumulas.FONTE_ID: "TJMS: súmulas pela tabela da página oficial",
        tjms_irdr.FONTE_ID: "TJMS: temas de IRDR pela página do NUGEPNAC",
        tjms_iac.FONTE_ID: "TJMS: temas de IAC pela página do NUGEPNAC",
        tjpb_irdr.FONTE_ID: "TJPB: IRDR pela página do NUGEPNAC",
        tjmmg_sumulas.FONTE_ID: "TJMMG: súmulas pela página oficial (regra tjmmg_v1)",
        tjam_irdr.FONTE_ID: "TJAM: temas de IRDR pelo artigo do NUGEP",
        trf4_sumulas.FONTE_ID: "TRF4: súmulas pela página oficial",
        trf4_irdr.FONTE_ID: "TRF4: IRDR pela lista oficial",
        trf4_iac.FONTE_ID: "TRF4: IAC pela lista oficial",
        trf2_sumulas.FONTE_ID: "TRF2: súmulas pela página oficial",
        tru2_sumulas.FONTE_ID: "TRU2: súmulas da Turma Regional de Uniformização (página do TRF2)",
        tru5_teses.FONTE_ID: "TRU5: teses fixadas pela página da TRU (JEF/TRF5)",
        tru6_teses.FONTE_ID: "TRU6: teses pela página de teses e representativos do TRF6",
        trf5_irdr.FONTE_ID: "TRF5: IRDR pelo PDF de levantamento do NUGEPNAC (regra trf5_v1)",
        trf5_iac.FONTE_ID: "TRF5: IAC pelo PDF de levantamento do NUGEPNAC (regra trf5_v1)",
        trf6_irdr.FONTE_ID: "TRF6: IRDR pela tabela do NUGEPNAC (número do processo)",
        trf6_iac.FONTE_ID: "TRF6: IAC pela tabela do NUGEPNAC (número do processo)",
        trt4_sumulas.FONTE_ID: "TRT4: súmulas pela página oficial",
        trt4_teses.FONTE_ID: "TRT4: teses jurídicas prevalecentes pela página oficial",
        trt15_sumulas.FONTE_ID: "TRT15: súmulas pelo PDF oficial (versão compilada)",
        trt6_teses.FONTE_ID: "TRT6: teses prevalecentes pela página oficial",
        **{f: fonte.ajuda for f, fonte in pangea_bnp_tribunais.FONTES.items()},
    }
    p_planilha = fontes.add_parser(
        stf_planilha_rg.FONTE_ID,
        help="STF: planilha de repercussão geral exportada à mão do painel, sem acesso à rede",
    )
    p_planilha.add_argument(
        "--arquivo", type=Path, help="caminho do .xlsx (padrão: o mais novo de dados/entrada/stf)"
    )
    p_planilha.set_defaults(funcao=_coletar_planilha_do_stf)
    for fonte_id, ajuda in ajudas.items():
        p_stf = fontes.add_parser(fonte_id, help=ajuda)
        p_stf.add_argument(
            "--inspecionar",
            action="store_true",
            help="só lê a fonte e mostra estrutura, totais e exemplos, sem gravar no banco",
        )
        if fonte_id in stf_paginas_sumulas.FONTES_EM_RODIZIO:
            p_stf.add_argument(
                "--completo",
                action="store_true",
                help="lê todas as páginas, sem teto; só para uso manual, nunca na rodada",
            )
        if fonte_id == pangea_bnp.FONTE_ID:
            p_stf.add_argument(
                "--guardadas",
                action="store_true",
                help="relê as respostas da última leitura completa, sem acessar o site",
            )
        p_stf.set_defaults(funcao=_coletar_stf)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Executa o subcomando pedido e devolve o código de saída."""
    args = montar_parser().parse_args(argv)
    resultado: int = args.funcao(args)
    return resultado


if __name__ == "__main__":
    sys.exit(main())
