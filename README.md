# Futebol Quiz FC

Automação do perfil [@futebolquizfc](https://www.instagram.com/futebolquizfc/): Reels de quiz de futebol
narrados, publicados pela API oficial da Meta (Instagram + Página do Facebook).

- **10 temas**: quem é esse jogador (trajetória), que final foi essa, que ano foi esse, quem jogou mais,
  que time é esse, que estádio é esse, em que time ele nunca jogou, verdade ou mentira, em que time eles jogaram
  juntos e pergunta de craque (banco com dezenas de modelos de pergunta cruzados com toda a base).
  Só vai ao ar o formato que o dono do perfil aprovou (`APPROVED` em `src/fqfc/state.py`).
- **Dados conferidos**: carreira pela ficha da Wikipedia **e** pelo Wikidata (só entra o que bate nas duas),
  fotos reais do Wikimedia Commons com licença livre e crédito do autor na legenda.
- **Ritmo**: 1 Reel por dia até 03/01/2027, 2 por dia na semana seguinte e 3 por dia (teto) a partir de 11/01.
- **Analista de domingo**: mede cada tema e dá mais espaço aos que funcionam, sem abandonar os outros.
- **Juiz**: responde só a primeira pessoa que acertar cada Reel. As respostas ficam aqui só como hash.

Segredos ficam apenas nos *Secrets* do GitHub. A pasta `state/` guarda a agenda e as métricas (sem respostas).
