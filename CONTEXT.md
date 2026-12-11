# ponto-bot

Automação de registro de ponto via Telegram. Agenda 4 batidas diárias no site de ponto, executa via browser headless, notifica resultados.

## Language

**Batida**:
Um dos 4 registros de ponto do dia.
_Avoid_: ponto, registro, clock-in
Types: Entrada, Saída Almoço, Retorno Almoço, Saída.

**Agendamento**:
Ato de criar as 4 Batidas do dia via comando `/agendar`. Cada Batida recebe um horário exato (hora base + Variação sorteada) e fica pendente até ser executada ou cancelada. Existe no máximo 1 Agendamento por dia — chamadas subsequentes são recusadas até que o atual seja cancelado.
_Avoid_: schedule, programação

**Variação**:
Deslocamento aleatório em minutos (±N), simétrico, sorteado no momento do Agendamento. Cada tipo de Batida tem sua própria faixa de Variação configurada.
_Avoid_: randomização, jitter

**Cancelamento**:
Remoção de todas as Batidas pendentes do Agendamento do dia via comando `/cancelar`. Batidas já executadas ou perdidas não são afetadas.
_Avoid_: parar, deletar, stop

**Execução**:
Ato de realizar uma Batida — login no site + clique no botão. Resulta em Sucesso ou Falha.
_Avoid_: bater, disparar

**Falha**:
Erro durante a Execução de uma Batida (login inválido, site fora do ar, botão indisponível). Não há retry automático; o usuário é notificado e resolve manualmente.
_Avoid_: erro, exceção

**Batida Perdida**:
Batida cujo horário agendado passou enquanto o container estava offline. É ignorada permanentemente; o usuário é notificado para resolver manualmente na plataforma.
_Avoid_: missed, pulada

## Relationships

- Agendamento cria 4 Batidas (Entrada, Saída Almoço, Retorno Almoço, Saída)
- Batida tem uma Variação (±N minutos, sorteada no Agendamento)
- Execução de uma Batida resulta em Sucesso, Falha, ou Batida Perdida
- Cancelamento remove todas as Batidas pendentes do Agendamento atual