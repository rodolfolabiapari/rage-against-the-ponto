# ponto-bot

Automação de registro de ponto via Telegram. Agenda 4 batidas diárias no site de ponto, executa via browser headless, notifica resultados.

## Language

**Batida**:
Um dos 4 registros de ponto do dia.
_Avoid_: ponto, registro, clock-in
Types: Entrada, Saída Almoço, Retorno Almoço, Saída.

**Agendamento**:
Ato de criar as 4 Batidas do dia via comando `/agendar`. Entrada, Saída Almoço e Saída recebem um horário exato (hora base + Variação sorteada); o Retorno Almoço é derivado da Saída Almoço + Intervalo. Existe no máximo 1 Agendamento ativo por dia — chamadas subsequentes são recusadas até que o atual seja cancelado.
_Avoid_: schedule, programação

**Variação**:
Deslocamento aleatório em minutos (±N), simétrico, sorteado no momento do Agendamento, aplicado à Entrada, à Saída Almoço e à Saída.
_Avoid_: randomização, jitter

**Intervalo**:
Duração do almoço, sorteada entre `ALMOCO_MIN` e `ALMOCO_MAX` no momento do Agendamento. O Retorno Almoço é sempre Saída Almoço + Intervalo e nunca passa de 1h.
_Avoid_: pausa, lunch

**Jornada**:
Minutos efetivamente trabalhados no dia: Saída − Entrada − Intervalo. Deve ser ≥ `JORNADA_MIN` (8h). Se o sorteio ficar abaixo, a Saída é empurrada para o mínimo que fecha a Jornada e o usuário é avisado.
_Avoid_: carga horária, expediente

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
Batida cujo horário agendado passou sem Execução — container offline ou horário já vencido no momento do Agendamento. É ignorada permanentemente; o usuário é notificado para resolver manualmente na plataforma.
_Avoid_: missed, pulada

**Lembrete**:
Mensagem diária (dias e hora configuráveis) perguntando se o usuário quer criar o Agendamento do dia. Silenciosa, com botões "Agendar agora" e "Hoje não". Não envia se já houver Agendamento ativo.
_Avoid_: reminder, alerta

**Aviso**:
Mensagem silenciosa enviada `AVISO_ANTECEDENCIA_MIN` minutos antes de uma Batida, com o horário exato sorteado no Agendamento. Se a Batida estiver mais perto que isso, é enviada imediatamente.
_Avoid_: alerta, notificação

## Relationships

- Agendamento cria 4 Batidas (Entrada, Saída Almoço, Retorno Almoço, Saída)
- Entrada, Saída Almoço e Saída têm uma Variação (±N minutos, sorteada no Agendamento)
- Intervalo define o Retorno Almoço e entra no cálculo da Jornada
- Jornada = Saída − Entrada − Intervalo, com mínimo de 8h
- Execução de uma Batida resulta em Sucesso, Falha, ou Batida Perdida
- Cancelamento remove todas as Batidas pendentes do Agendamento atual
- Lembrete oferece criar o Agendamento do dia
- Aviso antecede uma Batida e é cancelado junto com ela