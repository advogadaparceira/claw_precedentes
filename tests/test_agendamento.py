"""Rodada semanal e agendamento executados em pasta temporária, com programas falsos (brief 041)."""

import os
import plistlib
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).parents[1]
NOME = "com.claw_precedentes.coleta"
MODELO = f"config/launchd/{NOME}.plist.exemplo"

pytestmark = pytest.mark.skipif(
    not all(Path("/usr/bin", nome).exists() for nome in ("lockf", "plutil")),
    reason="os scripts são do macOS",
)

# anota a chamada; o código de saída de cada passo vem de um arquivo com o nome dele
UV = """#!/bin/bash
base=$(dirname "$0")
if [ "$3" = "-c" ]; then exit "$(cat "$base/sai_config" 2>/dev/null || echo 0)"; fi
shift 4
echo "$*" >> "$base/chamadas"
if [ "$1" = "qualidade" ]; then echo "TUDO CERTO"; echo "relatório: x.md"; fi
if [ -e "$base/demora_$1" ]; then
  trap 'echo "terminou $1" >> "$base/chamadas"; exit 130' TERM
  touch "$base/comecou"
  for _ in $(seq 200); do sleep 0.05; done
fi
exit "$(cat "$base/sai_$1" 2>/dev/null || echo 0)"
"""
LAUNCHCTL = """#!/bin/bash
base=$(dirname "$0")
echo "$*" >> "$base/launchctl.txt"
case "$1" in
  print) [ -e "$base/ligado" ] ;;
  bootstrap) touch "$base/ligado" ;;
  bootout) rm "$base/ligado" ;;
esac
"""
ANOTA = """#!/bin/bash
echo "$*" >> "$(dirname "$0")/$(basename "$0").txt"
"""


class Projeto:
    """Cópia dos scripts numa pasta com espaço e ``&`` no nome, e programas falsos no PATH."""

    def __init__(self, base: Path) -> None:
        self.pasta = base / "meu projeto & cia"
        self.bin = base / "bin"
        self.casa = base / "casa"
        for pasta in (self.pasta / "scripts", self.pasta / "config/launchd", self.bin, self.casa):
            pasta.mkdir(parents=True)
        for relativo in ("scripts/coleta_semanal.sh", "scripts/agendamento.sh", MODELO):
            shutil.copy(RAIZ / relativo, self.pasta / relativo)
        falsos = {"uv": UV, "launchctl": LAUNCHCTL, "osascript": ANOTA, "caffeinate": ANOTA}
        for nome, texto in falsos.items():
            (self.bin / nome).write_text(texto)
            (self.bin / nome).chmod(0o755)
        self.ambiente = {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "HOME": str(self.casa),
            "LANG": "pt_BR.UTF-8",
            "TMPDIR": os.environ.get("TMPDIR", "/tmp"),
        }
        self.plist = self.casa / "Library/LaunchAgents" / f"{NOME}.plist"
        self.trava = self.pasta / "dados/logs/rodada.trava"

    def abrir(self, script: str, *args: str) -> "subprocess.Popen[str]":
        return subprocess.Popen(
            ["/bin/bash", str(self.pasta / "scripts" / script), *args],
            env=self.ambiente,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

    def rodar(self, script: str, *args: str) -> tuple[int, str]:
        processo = self.abrir(script, *args)
        saida, _ = processo.communicate(timeout=30)
        return processo.returncode, saida

    def agendar(self, *args: str) -> tuple[int, str]:
        return self.rodar("agendamento.sh", *args)

    def sai(self, passo: str, codigo: int) -> None:
        (self.bin / f"sai_{passo}").write_text(str(codigo))

    def lido(self, nome: str) -> list[str]:
        arquivo = self.bin / nome
        return arquivo.read_text().splitlines() if arquivo.exists() else []

    def comecar_demorada(self, passo: str) -> "subprocess.Popen[str]":
        """Rodada parada no meio de um passo."""
        (self.bin / f"demora_{passo}").touch()
        processo = self.abrir("coleta_semanal.sh")
        for _ in range(200):
            if (self.bin / "comecou").exists():
                return processo
            time.sleep(0.05)
        processo.kill()
        raise AssertionError("a rodada não chegou ao passo")


PASSOS = [
    "coletar todas",
    "verificar --da-rodada",
    "exportar canonico --se-mudou",
    "copia-seguranca",
    "classificar acervo",
    "qualidade",
]


@pytest.fixture
def projeto(tmp_path: Path) -> Projeto:
    return Projeto(tmp_path)


def test_rodada_na_ordem_com_aviso(projeto: Projeto) -> None:
    codigo, saida = projeto.rodar("coleta_semanal.sh")
    assert codigo == 0, saida
    assert projeto.lido("chamadas") == PASSOS
    assert projeto.lido("caffeinate.txt")[0].startswith("-i -w ")
    assert projeto.lido("osascript.txt")[-1].endswith("TUDO CERTO")


@pytest.mark.parametrize(
    ("passo", "nome"),
    [
        ("coletar", "coleta"),
        ("verificar", "verificação"),
        ("exportar", "exportação"),
        ("copia-seguranca", "cópia de segurança"),
        ("classificar", "classificação"),
    ],
)
def test_falha_em_um_passo_nao_impede_os_outros(projeto: Projeto, passo: str, nome: str) -> None:
    projeto.sai(passo, 2)
    codigo, saida = projeto.rodar("coleta_semanal.sh")
    assert codigo == 1
    assert f"FALHOU: {nome} (código 2)" in saida
    assert projeto.lido("chamadas") == [*PASSOS[:5], f"qualidade --passo-com-falha {nome}"]


def test_falha_no_relatorio_aparece_no_aviso(projeto: Projeto) -> None:
    projeto.sai("qualidade", 1)
    codigo, _ = projeto.rodar("coleta_semanal.sh")
    assert codigo == 1
    assert "não foi gerado" in projeto.lido("osascript.txt")[-1]


def test_ollama_fechado_e_copia_sem_destino_nao_sao_falha(projeto: Projeto) -> None:
    projeto.sai("classificar", 5)
    projeto.sai("verificar", 5)
    projeto.sai("config", 3)
    codigo, saida = projeto.rodar("coleta_semanal.sh")
    assert codigo == 0
    assert "destino_copia não configurado" in saida
    assert projeto.lido("chamadas") == [p for p in PASSOS if p != "copia-seguranca"]


def test_trava_e_interrupcao(projeto: Projeto) -> None:
    primeira = projeto.comecar_demorada("classificar")
    try:
        codigo, saida = projeto.rodar("coleta_semanal.sh")
        assert codigo == 75 and "já existe uma rodada em andamento" in saida
        assert "Rodada em andamento desde" in projeto.agendar("estado")[1]
        # encerrar a rodada repassa o pedido ao passo, que grava o próprio fim
        primeira.send_signal(signal.SIGTERM)
        assert primeira.wait(timeout=20) == 143
    finally:
        primeira.kill()
        primeira.communicate()
    assert projeto.lido("chamadas") == [*PASSOS[:5], "terminou classificar"]
    estado = projeto.agendar("estado")[1]
    assert "INTERROMPIDA" in estado and "código 143" in estado
    # a trava sumiu com o processo: a próxima rodada começa
    (projeto.bin / "demora_classificar").unlink()
    assert projeto.rodar("coleta_semanal.sh")[0] == 0


def test_instalar_e_repetir_sem_duplicar(projeto: Projeto) -> None:
    codigo, saida = projeto.agendar("instalar")
    assert codigo == 0, saida
    assert "instalado e ligado" in saida and "Próxima rodada: " in saida and "03:00" in saida
    assert "AVISO" not in saida
    dados = plistlib.loads(projeto.plist.read_bytes())
    pasta = str(projeto.pasta.resolve())
    assert dados["ProgramArguments"] == ["/bin/bash", f"{pasta}/scripts/coleta_semanal.sh"]
    assert dados["WorkingDirectory"] == pasta
    assert dados["EnvironmentVariables"]["PATH"] == f"{projeto.bin}:/usr/bin:/bin"
    assert dados["StandardOutPath"] == f"{pasta}/dados/logs/coleta_semanal.log"
    assert dados["StartCalendarInterval"] == {"Weekday": 0, "Hour": 3, "Minute": 0}
    assert b"__" not in projeto.plist.read_bytes()
    assert (projeto.pasta / "dados/logs").is_dir()
    codigo, saida = projeto.agendar("instalar")
    assert codigo == 0 and "já estava instalado" in saida
    assert sum(c.startswith("bootstrap") for c in projeto.lido("launchctl.txt")) == 1
    assert len(list(projeto.plist.parent.iterdir())) == 1


def test_instalar_avisa_sem_destino_da_copia(projeto: Projeto) -> None:
    projeto.sai("config", 3)
    codigo, saida = projeto.agendar("instalar")
    assert codigo == 0 and "AVISO: destino_copia não está definido" in saida


def test_estado_rodar_agora_e_remover(projeto: Projeto) -> None:
    saida = projeto.agendar("estado")[1]
    assert "Agendamento: desligado" in saida and "Última rodada: nenhuma" in saida
    codigo, saida = projeto.agendar("rodar-agora")
    assert codigo == 1 and "instalar" in saida
    projeto.agendar("instalar")
    assert projeto.agendar("rodar-agora")[0] == 0
    assert projeto.lido("launchctl.txt")[-1] == f"kickstart gui/{os.getuid()}/{NOME}"
    projeto.sai("coletar", 1)
    projeto.rodar("coleta_semanal.sh")
    saida = projeto.agendar("estado")[1]
    assert "Agendamento: ligado" in saida and "com falha (código 1)" in saida
    for _ in range(2):  # repetir também não falha
        assert projeto.agendar("remover")[0] == 0
    assert not projeto.plist.exists()
    assert "Agendamento: desligado" in projeto.agendar("estado")[1]


def test_comando_desconhecido(projeto: Projeto) -> None:
    codigo, saida = projeto.agendar()
    assert codigo == 2 and "uso:" in saida
