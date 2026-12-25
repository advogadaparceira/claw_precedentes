#!/bin/bash
# Agendamento da rodada semanal no macOS (brief 041).
# Uso: ./scripts/agendamento.sh instalar | estado | rodar-agora | remover
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
projeto=$PWD
nome=com.claw_precedentes.coleta
modelo=config/launchd/$nome.plist.exemplo
destino=$HOME/Library/LaunchAgents/$nome.plist
dominio=gui/$(id -u)
log=dados/logs/coleta_semanal.log
estado=dados/logs/ultima_rodada.txt

ligado() { launchctl print "$dominio/$nome" > /dev/null 2>&1; }

rodando() {
  [ -e dados/logs/rodada.trava ] && ! lockf -s -k -t 0 dados/logs/rodada.trava true
}

campo() { sed -n "s/^$1=//p" "$estado" 2>/dev/null; }

proxima() {
  local dia hora minuto hoje faltam agora
  dia=$(plutil -extract StartCalendarInterval.Weekday raw "$destino") || return 1
  hora=$(plutil -extract StartCalendarInterval.Hour raw "$destino") || return 1
  minuto=$(plutil -extract StartCalendarInterval.Minute raw "$destino") || return 1
  hoje=$(date +%w)
  agora=$((10#$(date +%H) * 60 + 10#$(date +%M)))
  faltam=$(((dia - hoje + 7) % 7))
  if [ "$faltam" -eq 0 ] && [ "$agora" -ge $((hora * 60 + minuto)) ]; then faltam=7; fi
  printf '%s às %02d:%02d\n' "$(date -v+"${faltam}"d '+%d/%m/%Y')" "$hora" "$minuto"
}

montar() { # arquivo de saída
  local uv
  uv=$(command -v uv) || { echo "o programa uv não foi encontrado" >&2; return 1; }
  cp "$modelo" "$1" &&
    plutil -remove ProgramArguments.1 "$1" && # em lista, -replace insere em vez de trocar
    plutil -insert ProgramArguments.1 -string "$projeto/scripts/coleta_semanal.sh" "$1" &&
    plutil -replace WorkingDirectory -string "$projeto" "$1" &&
    plutil -replace EnvironmentVariables.PATH -string "$(dirname "$uv"):/usr/bin:/bin" "$1" &&
    plutil -replace StandardOutPath -string "$projeto/$log" "$1" &&
    plutil -replace StandardErrorPath -string "$projeto/$log" "$1" &&
    plutil -lint -s "$1"
}

instalar() {
  local novo
  mkdir -p dados/logs "$(dirname "$destino")" || exit 1
  novo=$(mktemp) || exit 1
  if ! montar "$novo"; then
    rm -f "$novo"
    echo "não deu para montar o agendamento; nada foi mudado" >&2
    exit 1
  fi
  if ligado && cmp -s "$novo" "$destino"; then
    rm -f "$novo"
    echo "O agendamento já estava instalado e ligado."
  else
    if ligado; then
      if rodando; then
        rm -f "$novo"
        echo "há uma rodada em andamento; espere ela terminar e repita" >&2
        exit 1
      fi
      launchctl bootout "$dominio/$nome" 2>/dev/null
    fi
    mv "$novo" "$destino" && chmod 644 "$destino" || exit 1
    # o macOS leva um instante para soltar o agendamento anterior
    for _ in 1 2 3 4 5; do
      launchctl bootstrap "$dominio" "$destino" 2>/dev/null && break
      ligado && break
      sleep 1
    done
    if ! ligado; then
      echo "o macOS não aceitou o agendamento; o arquivo está em $destino" >&2
      exit 1
    fi
    echo "Agendamento instalado e ligado."
  fi
  echo "Próxima rodada: $(proxima)"
  uv run python -c "import sys; from claw_precedentes.config import carregar_config; sys.exit(0 if carregar_config().destino_copia else 3)"
  case $? in
    0) ;;
    3) echo "AVISO: destino_copia não está definido em config/config.toml; a cópia de segurança será pulada." ;;
    *) echo "AVISO: config/config.toml não pôde ser lido; a rodada vai falhar até ele ser corrigido." ;;
  esac
}

mostrar_estado() {
  if ligado; then
    echo "Agendamento: ligado"
    echo "Próxima rodada: $(proxima)"
  else
    echo "Agendamento: desligado"
  fi
  if rodando; then
    echo "Rodada em andamento desde $(campo inicio)"
  elif [ ! -e "$estado" ]; then
    echo "Última rodada: nenhuma"
  elif [ -z "$(campo fim)" ]; then
    echo "Última rodada: começou em $(campo inicio) e foi interrompida sem registrar o fim"
  else
    echo "Última rodada: de $(campo inicio) a $(campo fim)"
    if [ "$(campo codigo)" = 0 ]; then
      echo "Como terminou: sem falha nos passos"
    else
      echo "Como terminou: com falha (código $(campo codigo))"
    fi
    echo "Relatório: $(campo resultado)"
  fi
  echo "Andamento e detalhes: $log"
}

rodar_agora() {
  if ! ligado; then
    echo "o agendamento não está ligado; rode antes: ./scripts/agendamento.sh instalar" >&2
    exit 1
  fi
  if rodando; then
    echo "já há uma rodada em andamento desde $(campo inicio)"
    exit 0
  fi
  launchctl kickstart "$dominio/$nome" || exit 1
  echo "Rodada iniciada em segundo plano. Pode fechar o Terminal; um aviso aparece no fim."
  echo "Para acompanhar: ./scripts/agendamento.sh estado"
}

remover() {
  if ligado; then
    launchctl bootout "$dominio/$nome" || exit 1
  fi
  rm -f "$destino"
  echo "Agendamento desligado e retirado. O banco e os relatórios continuam onde estão."
}

case "${1:-}" in
  instalar) instalar ;;
  estado) mostrar_estado ;;
  rodar-agora) rodar_agora ;;
  remover) remover ;;
  *)
    echo "uso: ./scripts/agendamento.sh instalar | estado | rodar-agora | remover" >&2
    exit 2
    ;;
esac
