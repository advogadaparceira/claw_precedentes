#!/bin/bash
# Rodada semanal (briefs 030, 036, 041 e 046): coleta todas as fontes; confere o acervo pelas
# notícias; gera o arquivo dos outros projetos, se houve mudança; copia o banco, se o destino
# estiver configurado; classifica o que falta; e gera o relatório de qualidade. A falha em um
# passo não impede os seguintes e aparece no relatório, no aviso do macOS e no código de saída.
# Feita para o LaunchAgent: instale e inicie com scripts/agendamento.sh. Compatível com o bash
# 3.2 do macOS.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
mkdir -p dados/logs
estado=dados/logs/ultima_rodada.txt

# trava: some sozinha quando este processo acaba, mesmo se ele for morto
exec 9>dados/logs/rodada.trava
if ! lockf -s -t 0 9; then
  echo "já existe uma rodada em andamento; esta não começou"
  exit 75
fi
# o Mac não dorme enquanto este processo existir
caffeinate -i -w $$ 9>&- &

falhas=()
filho=""
interrompida=0
inicio=$(date '+%d/%m/%Y %H:%M:%S')
printf 'inicio=%s\n' "$inicio" > "$estado"

parar() {
  interrompida=1
  [ -n "$filho" ] && kill -TERM "$filho" 2>/dev/null
}
trap parar TERM INT HUP

# roda um passo e guarda o código dele em $codigo; um pedido de parada é repassado ao passo
rodar() {
  echo "=== $(date '+%d/%m/%Y %H:%M:%S') $*"
  "$@" &
  filho=$!
  wait "$filho"
  codigo=$?
  while kill -0 "$filho" 2>/dev/null; do
    wait "$filho"
    codigo=$?
  done
  filho=""
}

encerrar() { # código, resultado
  printf 'inicio=%s\nfim=%s\ncodigo=%s\nresultado=%s\n' \
    "$inicio" "$(date '+%d/%m/%Y %H:%M:%S')" "$1" "$2" > "$estado"
  echo "=== $2 (código $1)"
  exit "$1"
}

passo() { # nome, comando...
  local nome=$1
  shift
  [ "$interrompida" -eq 1 ] && encerrar 143 "INTERROMPIDA"
  rodar "$@"
  [ "$interrompida" -eq 1 ] && encerrar 143 "INTERROMPIDA"
  # 5: passo da IA pulado porque o Ollama está fechado; o relatório avisa, e não é falha
  if [ "$codigo" -ne 0 ] &&
    ! { [[ "$nome" == "classificação" || "$nome" == "verificação" ]] && [ "$codigo" -eq 5 ]; }; then
    echo "FALHOU: $nome (código $codigo)"
    falhas+=("$nome")
  fi
}

cli=(uv run python -m claw_precedentes.cli)
passo "coleta" "${cli[@]}" coletar todas
passo "verificação" "${cli[@]}" verificar --da-rodada
passo "exportação" "${cli[@]}" exportar canonico --se-mudou
uv run python -c "import sys; from claw_precedentes.config import carregar_config; sys.exit(0 if carregar_config().destino_copia else 3)"
case $? in
  0) passo "cópia de segurança" "${cli[@]}" copia-seguranca ;;
  3) echo "cópia de segurança pulada: destino_copia não configurado" ;;
  *) falhas+=("configuração") ;;
esac
passo "classificação" "${cli[@]}" classificar acervo

opcoes=()
for nome in ${falhas[@]+"${falhas[@]}"}; do
  opcoes+=(--passo-com-falha "$nome")
done
saida=dados/logs/qualidade_saida.txt
"${cli[@]}" qualidade ${opcoes[@]+"${opcoes[@]}"} > "$saida"
if [ $? -eq 0 ]; then
  cat "$saida"
  linha=$(head -1 "$saida")
else
  falhas+=("relatório de qualidade")
  linha="ATENÇÃO: o relatório de qualidade não foi gerado"
fi
rm -f "$saida"
osascript -e 'on run argv' -e 'display notification (item 1 of argv) with title "claw_precedentes: rodada semanal"' -e 'end run' "$linha" || true
[ ${#falhas[@]} -eq 0 ] && encerrar 0 "$linha"
encerrar 1 "$linha"
