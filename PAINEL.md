# PAINEL.md: especificação do painel

Painel único do Prospector Axos Hub, para o Programa Atlas e o Axos Relatórios, com **medições e verificações separadas por produto** (decisão de 19/12/2026). O produto completo está em `PRD.md`; o agente, em `AGENT.md`.

> Status: protótipo visual (dados fictícios, conteúdo em grafite desde 20/12/2026): https://claude.ai/artifact/SLtcQCwskCRFVyvXx4ueXV. Código em `frontend/` desde 20/12/2026, em localhost: login, Medições, Verificações, Conversas, Leads, Campanhas e Configurações prontos.

---

## 1. Princípios

1. **Abrir e entender em 5 segundos**: o número que importa (calls agendadas) aparece primeiro.
2. **Conversas no centro**: o Marcos passa a maior parte do tempo na caixa de conversas, então ela precisa ser a melhor tela.
3. **Poucas cores, muito espaço**: a cor só aparece quando significa algo (status, ação, alerta).
4. **Funciona no celular**: o Marcos vai assumir conversas pelo telefone.
5. **Nada escondido**: toda ação da IA aparece na conversa, como linha de evento.

## 2. Base visual (ARTDESIGN-AXOS)

Fonte única: `C:\ARTDESIGN-AXOS\axos-design\tokens\dist\tokens.css`, importado no `index.css` e mapeado no tema do Tailwind 4 (`@theme`). Nunca usar cor, fonte ou raio fora dos tokens.

| Uso | Token | Valor |
|---|---|---|
| Fundo da página | `--axos-color-bg` | `#07182B` |
| Cartões, menu, painéis | `--axos-color-surface` | `#0D2D4D` |
| Barra superior, destaque de seleção | `--axos-color-navy` | `#0A2540` |
| Bordas e divisórias | `--axos-color-border` | `#1B3F66` |
| Texto principal | `--axos-color-text` | `#E8EEF5` |
| Texto secundário, rótulos | `--axos-color-text-muted` | `#9FB3C8` |
| Ação principal, item ativo, número-chave | `--axos-color-gold` | `#C9A24B` |
| Sucesso (agendado, conectado) | `--axos-color-success` | `#30A46C` |
| Erro, opt-out, desconectado | `--axos-color-danger` | `#E5484D` |
| Fonte | `--axos-font-ui` | Archivo (400 / 500 / 600) |
| Raio | `--axos-radius-base` | 5px em tudo (botão, cartão, input, balão) |
| Espaços | `--axos-space-1…8` | 4 / 8 / 12 / 16 / 24 / 32 px |

**Área de conteúdo em grafite** (decisão de 20/12/2026): o menu lateral continua com os tokens azul-marinho acima; o conteúdo usa a camada do Prospector:

| Uso no conteúdo | Variável | Valor |
|---|---|---|
| Fundo | `--prospector-bg` | `#191919` |
| Cartões | `--prospector-surface` | `#252525` |
| Destaque, item selecionado | `--prospector-raised` | `#303030` |
| Bordas | `--prospector-border` | `#404040` |
| Texto | `--prospector-text` | `#EFEFEF` |
| Texto secundário | `--prospector-text-muted` | `#A6A6A6` |
| Balão da IA e do Marcos (24/12/2026) | `--prospector-balao-agente` | `#FFFFFF` |
| Balão do contato (24/12/2026) | `--prospector-balao-contato` | `#98C9F2` |
| Texto dos balões (grafite) | `--prospector-balao-texto` | `#252525` |

Dourado, verde e vermelho continuam os tokens da base.

**Regras fixas**: só tema escuro, sem emojis, ícones `lucide-react` com traço 1.5, contraste WCAG AA e alvo de toque de 44px no celular.

**Dourado com parcimônia**: só no botão principal de cada tela, no item ativo do menu e no número-chave do funil. Nunca em textos longos.

**Lacuna nos tokens**: não existe cor de *atenção* (amarelo/laranja) nem de *informação*. Por isso:
- status neutros usam o texto secundário com borda;
- "atenção" usa o dourado com contorno, não preenchido.
- Se precisar de uma cor nova, ela entra como camada de produto no `axos-design` (`tokens/products/prospector.tokens.json`) e é registrada em `docs/melhorias/registro.md`, nunca direto no painel.

### Tipografia

| Elemento | Tamanho | Peso |
|---|---|---|
| Título da tela | 20px | 600 |
| Título de cartão | 14px | 600 |
| Número grande (KPI) | 32px | 600 |
| Texto | 14px | 400 |
| Rótulo / legenda | 12px | 500, texto secundário |
| Balão de conversa | 15px | 400 |

## 3. Estrutura geral

### Desktop (≥ 1024px)
```
┌───────────┬──────────────────────────────────────────────────────┐
│ AXOS      │  Medições                              [14 dias ▾]   │
│ Prospector│──────────────────────────────────────────────────────│
│           │                                                      │
│ ▸ Medições│  [Visão geral | Programa Atlas | Axos Relatórios]    │
│ Verificações                                                     │
│   Conversas (3)                                                  │
│   Leads   │                                                      │
│   Campanhas                                                      │
│   Garimpo │                                                      │
│           │                                                      │
│───────────│                                                      │
│ ● Programa Atlas · conectado                                     │
│ ● Axos Relatórios · conectado                                    │
│ Configurações                                                    │
│ Marcos  ⎋ │                                                      │
└───────────┴──────────────────────────────────────────────────────┘
```

- **Menu lateral** (240px, fundo `surface`): logo Axos, itens com ícone e texto, item ativo com barra dourada à esquerda.
  - Em **Conversas**, um contador de conversas esperando o Marcos (handoff).
- **Rodapé do menu**: status da Evolution (ponto verde "Conectada" ou vermelho "Desconectada", que leva às Configurações), Configurações, usuário e sair.
- **Barra superior**: título da tela à esquerda; à direita, o período. Em Medições, abas de produto logo abaixo do título; em Conversas e Leads, filtro por produto.
- O produto escolhido fica salvo na URL (`?produto=programa-atlas`), assim dá para favoritar.
- **Rodapé do menu**: um status por número de WhatsApp (Programa Atlas e Axos Relatórios); clicar leva a Verificações.

### Celular (< 768px)
- O menu lateral vira **barra inferior** com 4 ícones: Medições, Conversas, Verificações, Mais (Leads, Campanhas, Garimpo e Configurações).
- Filtros num botão "Filtrar" que abre uma folha por baixo.
- Conversas: primeiro a lista; ao tocar, o chat ocupa a tela inteira com o botão voltar.

### Tablet (768–1023px)
- Menu lateral recolhido (só ícones, 64px), com o nome em tooltip.

## 4. Telas

### 4.1 Login
- Centralizado: marca "PROSPECTOR-AXOS", e-mail, senha (com mostrar/esconder), botão "Entrar" (dourado).
- Supabase Auth, sem cadastro público: o usuário é criado no Supabase e precisa estar em `public.operadores`.
- Mensagens que não revelam se o e-mail existe; aviso de "muitas tentativas" quando o Supabase limita.
- Depois de entrar, volta para a tela que a pessoa tentou abrir (só caminhos internos).
- "Esqueci a senha" manda o link para `/nova-senha`, onde se cria a senha nova (mínimo de 10 caracteres).
- O modo demonstração (`VITE_MODO_DEMO=1`) só vale no `npm run dev`; build de produção sempre exige login.

### 4.2 Medições (tela inicial)

Abas no topo: **Visão geral**, **Programa Atlas** e **Axos Relatórios**.

**Visão geral**: os dois produtos lado a lado, um cartão para cada, sempre no mesmo formato:
- nome, perfil do WhatsApp e instância, com o botão "Ver detalhes" (abre a aba do produto);
- etiquetas: conexão do número, campanha ativa ou pausada (dourado contornado) e o resumo das verificações ("10 de 10 em ordem" ou "2 pedem atenção"), que leva a Verificações;
- 5 números do funil: enviados, responderam, qualificados, **agendadas** (o único em dourado) e opt-out, cada um com a taxa sobre a etapa anterior;
- envios de hoje contra o limite, com a semana do aquecimento;
- "Precisa de você" do produto e o custo de IA do produto no mês.

Embaixo, a tabela **Comparativo** do período: uma linha por produto e o total (enviados, responderam, qualificados, agendadas, opt-out e custo de IA).

**Aba de um produto**: só os dados dele.
- 5 cartões de KPI grandes. Clicar num cartão abre Leads filtrada no produto e no status.
- **Atividade por dia**: barras de enviados (texto secundário) e respostas (dourado), com a leitura do dia ao passar o mouse.
- **Saúde do número**: conexão, último webhook, campanha, envios de hoje, bloqueios e denúncias, mensagens no número errado. Link para Verificações.
- **Precisa de você** (conversas em modo `humano` do produto) e **custo de IA** do produto.
- **Estado vazio** (nenhum envio ainda): "Nenhuma campanha rodando neste número" e botão "Importar leads".

### 4.2.1 Verificações

Checagens automáticas, com ícone e texto (nunca só cor): **em ordem** (verde), **pede atenção** (dourado contornado), **com falha** (vermelho) e **informação** (texto secundário).

- **Sistema** (vale para os dois números): backend no ar, worker de envio, banco, IA e modo de teste.
- **Um cartão por número** (Programa Atlas e Axos Relatórios), com o resumo no topo e a borda dourada se algo pede atenção:
  1. conexão com a Evolution;
  2. webhook recebendo mensagens (último evento);
  3. campanha ligada a este número (`instancia_evolution` certa);
  4. campanha ativa ou pausada;
  5. envios de hoje contra o limite;
  6. aquecimento do chip (semana e próximo limite);
  7. bloqueios e denúncias do dia (pausa automática em 3);
  8. taxa de resposta geral da campanha (o worker pausa abaixo de 3% depois de 50 abordagens; antes disso é só informação);
  9. mensagens no número errado em 24 h (evento `instancia_divergente`);
  10. erros de envio em 24 h.
- Item que pede atenção traz a ação ao lado ("Abrir campanha", "Abrir conversa").
- Botão "Verificar agora" refaz as checagens.

### 4.3 Conversas (tela principal de trabalho)

```
┌──────────────────────┬────────────────────────────────┬──────────────────┐
│ [Buscar...]          │ Carlos Mendes · Marina Azul    │ LEAD             │
│ [Todas|Você|IA|Enc.] │ Angra dos Reis/RJ   [Assumir]  │ Carlos Mendes    │
│──────────────────────│────────────────────────────────│ Marina Azul      │
│● Carlos Mendes   2min│        Oi Carlos, tudo bem?... │ +55 24 9....     │
│  Marina Azul         │  ┌────────────────────┐        │ Status: Respondeu│
│  "quanto custa?"  VOCÊ│  │Tudo, quem fala?    │        │ Score: 70        │
│──────────────────────│  └────────────────────┘        │──────────────────│
│  Ana Souza      15min│   ── IA registrou qualificação │ QUALIFICAÇÃO     │
│  Inspeções Y      IA │                                │ Barcos >45 pés:  │
│──────────────────────│        Sou assistente do...    │ sim, ~20         │
│  ...                 │                                │ Decisor: dono    │
│                      │────────────────────────────────│──────────────────│
│                      │ [IA respondendo. Assuma para   │ HISTÓRICO        │
│                      │  escrever]                     │ 15/12 importado  │
│                      │                                │ 16/12 abordado   │
└──────────────────────┴────────────────────────────────┴──────────────────┘
```

**Etapas do funil (pedido do Marcos, 20/12/2026: registrar as conversas de meio e de final de funil)**
- Vêm do status do lead: **topo** = novo, na fila, abordado ou sem resposta; **meio** = respondeu (em qualificação); **final** = qualificado ou agendado; **encerrada** = perdido ou opt-out.
- O banco grava um evento `etapa` (com `de`, `para` e a hora) a cada mudança de etapa, venha da IA, do worker ou do painel (gatilho `leads_etapa_funil`, migration `20261220010000_etapa_funil.sql`).
- No chat, a entrada no meio e no final do funil aparece como linha dourada ("Entrou no meio do funil"); cada conversa mostra a etiqueta da etapa (final em verde).

**Coluna 1: lista (320px; 300px entre 1024 e 1399px)**
- Busca por nome, empresa ou telefone.
- Filtro por produto (os dois, Programa Atlas ou Axos Relatórios); cada item mostra o produto ao lado da empresa.
- Abas: **Todas**, **Você** (handoff, aguardando o Marcos), **IA** (em andamento), **Encerradas**.
- Filtro **Etapa do funil**: Todas, Topo, Meio e Final, cada um com a contagem (some na aba Encerradas).
- Cada item mostra nome, empresa, trecho da última mensagem, tempo relativo e uma etiqueta de modo (`VOCÊ` em dourado contornado, `IA` em texto secundário, `PAUSADA`).
- Ponto de "não lida" quando chegou mensagem do lead que o Marcos ainda não viu.
- Ordenação: as que aguardam o Marcos primeiro, depois a mais recente.

**Coluna 2: chat**
- Cabeçalho com nome, empresa, cidade e as ações:
  - **Assumir**: a conversa vira `humano` e a IA para;
  - **Devolver à IA**;
  - menu `⋯` com **Pausar**, **Marcar como perdido**, **Recomeçar com a IA**, **Registrar opt-out** e **Ver no WhatsApp**. **Recomeçar com a IA** (21/12/2026, para testes) pede confirmação: a IA esquece a conversa até ali e começa do zero, perguntando o nome. A tela fica limpa e começa na linha "Recomeçada com a IA: daqui para baixo ela começa do zero" (Marcos, 24/12/2026). Nada é apagado: as mensagens de antes abrem no botão **Ver conversa anterior**, no topo do chat, e a lista mostra "Recomeçada, sem mensagens ainda" até chegar mensagem nova. O resumo que a IA escreveu sai do lead e fica guardado no evento. Quem estava "Agendado" volta a "Respondeu", e o horário da call fica livre na agenda (22/12/2026).
- Balões no estilo WhatsApp, com letra grafite de 16px e peso médio (500) nos dois lados (Marcos, 24/12/2026):
  - lead à esquerda (fundo azul-claro `#98C9F2`);
  - IA à direita (fundo branco, com o rótulo pequeno "IA");
  - Marcos à direita (fundo branco com borda dourada, rótulo "Você").
- **Linhas de evento** centralizadas, em texto pequeno e secundário: "IA registrou qualificação", "Call agendada para 19/12 às 15h", "Transferido para você: pediu preço". É assim que o Marcos vê tudo o que a IA fez. **Dúvida para você confirmar** (Marcos, 25/12/2026) não é linha: é um cartão com borda dourada, a pergunta em tamanho normal e o lembrete de clicar em Assumir para responder.
- Separador de data entre os dias.
- Campo de mensagem:
  - em modo **IA**, fica bloqueado com o aviso "A IA está conduzindo. Assuma para escrever." e o botão Assumir;
  - em modo **humano**, fica liberado. Enter envia, Shift+Enter quebra linha.
- Indicador "IA digitando…" enquanto o agente processa.
- **Tempo real**: Supabase Realtime nas tabelas `mensagens` e `conversas`; a mensagem nova aparece sem recarregar.

**Coluna 3: ficha do lead (300px, recolhível)**
- Dados do lead (nome, empresa, telefone, cidade, origem, campanha).
- Status editável por um seletor (opt-out pede confirmação e não volta); score só leitura. Status escolhido no painel grava o mesmo evento da IA (`qualificou`, `agendou`…, com `origem: painel`), para contar nas Medições.
- Respostas de qualificação (vindas de `registrar_qualificacao`).
- Linha do tempo de eventos.
- Observação livre do Marcos (salva automaticamente).
- No tablet e no celular, a ficha vira um botão "Ficha" que abre um painel por cima.

### 4.4 Leads

```
[Buscar...]  [Status ▾] [Campanha ▾] [Cidade ▾]        [Importar CSV] (dourado)
┌──┬───────────────┬──────────────┬──────────┬────────────┬───────┬────────┐
│☐ │ Nome          │ Empresa      │ Cidade   │ Status     │ Score │ Último │
├──┼───────────────┼──────────────┼──────────┼────────────┼───────┼────────┤
│☐ │ Carlos Mendes │ Marina Azul  │ Angra/RJ │ Respondeu  │  70   │ 2 min  │
└──┴───────────────┴──────────────┴──────────┴────────────┴───────┴────────┘
Selecionados (3): [Mover de campanha] [Tirar da fila] [Exportar CSV]
```

- Tabela com paginação (50 por página), ordenação por coluna e filtros combináveis (busca, produto, status, campanha, cidade), guardados no endereço: os números das Medições abrem a lista já filtrada.
- A lista inteira vem do banco de uma vez (em páginas de 1000) e é filtrada no navegador; serve bem até alguns milhares de leads.
- Clicar na linha abre a conversa do lead (ou a ficha, se ainda não foi abordado). A ficha de quem ainda não foi abordado tem "Colocar na fila" (com confirmação) ou "Tirar da fila".
- **Status como etiqueta**:
  - neutros (novo, na fila, abordado, sem resposta) em contorno com o texto secundário;
  - respondeu e qualificado em texto claro;
  - agendado em verde;
  - perdido e opt-out em vermelho discreto.
- Ações em lote: mover de campanha, colocar na fila (com confirmação), tirar da fila, exportar. Cada botão mostra quantos dos selecionados ele alcança. "Selecionar os N filtrados" pega a lista inteira, não só a página. A barra fica presa no pé da tela e o resultado aparece ao lado dela ("58 leads mudaram de campanha. 10 ficaram de fora porque já foram abordados.").
- **Só lead novo ou na fila muda de campanha**: quem já foi abordado continua no número do produto em que a conversa começou.
- O CSV exportado sai com ";" e acentos que o Excel brasileiro abre direto, e célula que começa com "=" não vira fórmula.
- No celular, a tabela vira **lista de cartões** (nome, empresa, status).

**Importar CSV (assistente em 3 passos, num modal)**
1. **Arquivo**: arrastar ou escolher; escolher a campanha; link "Baixar modelo de CSV".
2. **Conferir**: mapear as colunas (o sistema adivinha pelo nome) e mostrar a prévia das 10 primeiras linhas. O resumo diz "120 válidos · 8 duplicados · 3 telefones inválidos · 2 em opt-out", e os problemas aparecem listados e baixáveis.
3. **Confirmar**: "Importar 120 leads para o Programa Atlas" e escolher entre "entrar na fila agora" ou "só cadastrar" (o padrão).

Como funciona (20/12/2026):
- A planilha é lida no navegador: separador ";", "," ou tabulação, arquivo em UTF-8 ou no Windows-1252 do Excel. Arquivo .xlsx recebe a instrução de salvar como CSV. Até 5.000 linhas e 5 MB.
- A conferência e a gravação são do backend (`POST /api/leads/importar`, com `gravar: false` para só conferir), com a mesma regra: telefone em E.164, repetido na planilha, já na base, em opt-out. O backend confere de novo ao gravar.
- A lista de problemas mostra a linha da planilha e o telefone como foi digitado, e pode ser baixada.
- O botão "Importar" fica travado por um instante ao chegar no passo 3, para um clique duplo em "Continuar" não gravar sem querer.
- Sem campanha cadastrada, o assistente avisa que é preciso criar a campanha antes.

### 4.5 Campanhas

**Lista**: cartões, um por campanha. Cada cartão mostra:
- nome e produto;
- status (Ativa / Pausada), com um interruptor;
- o progresso de hoje ("12 de 20 envios");
- leads na fila e a taxa de resposta.

Também há o botão "Nova campanha".

**Editar campanha** (abas):
- **Geral**: nome, produto, objetivo da conversa, instância da Evolution.
- **Roteiro**: editor de texto grande para o playbook (o bloco `<playbook>` do `AGENT.md`), com contador de caracteres e o aviso "não coloque preço que não esteja aprovado".
- **Envio**:
  - limite diário;
  - janela de horário (dois intervalos);
  - dias da semana;
  - intervalo mínimo e máximo entre envios;
  - aquecimento automático (liga/desliga).
- **Follow-up**: dias do 1º e do 2º lembrete, ou desligar.
- **Mídias** (21/12/2026): arquivos que a IA pode enviar na conversa (imagem, vídeo, áudio e PDF), cada um com o "quando usar".
- **Testar**: simulador de conversa. O Marcos escreve como se fosse o lead e vê a resposta da IA com esse roteiro, sem enviar nada no WhatsApp. Serve para ajustar o roteiro com segurança.

Salvar mostra o aviso "As mudanças valem para as próximas mensagens".

Como funciona (20/12/2026):
- Rotas: `/campanhas`, `/campanhas/nova` (aceita `?produto=programa-atlas`) e `/campanhas/{id}`, com a aba no endereço (`?aba=testar`).
- **Lista**: cartões separados por produto. Cada cartão mostra a instância e o horário ("seg a sex, 9h–12h e 14h–18h"), o interruptor, "9 de 25 envios" hoje (o limite já com o aquecimento), a fila, a taxa de resposta (respostas sobre abordados, a mesma conta da pausa automática) e a situação do aquecimento. Avisa quando hoje não é dia de envio, quando a campanha está pausada com leads esperando e quando falta roteiro. Atalhos: Editar, Testar roteiro e Ver leads (abre Leads filtrada pela campanha).
- **Campanha nova nasce pausada.** Ativar pede confirmação; pausar é na hora, porque é o freio. Não deixa ativar sem roteiro, com mudanças sem salvar, nem com outra campanha ativa no mesmo número (o erro aparece dentro da confirmação).
- **O produto não muda** depois de criada a campanha. Ao criar, a instância do produto já vem preenchida (cada produto tem o seu número) e o backend recusa usar o número do outro produto.
- **Roteiro**: aviso de preço no topo e outro quando o texto cita valores em dinheiro ("R$ 297"), contador até 20.000 caracteres e um botão para começar pela estrutura sugerida.
- **Envio**:
  - limite de 1 a 50 por dia;
  - aquecimento automático: começa em 15 e sobe 10 por semana até o limite, com a prévia "Hoje: até 25 por dia. Chega a 50 em 08/01". Religar o aquecimento recomeça do 15;
  - horário com pausa de almoço opcional e os dias da semana;
  - intervalo em minutos (o banco guarda em segundos). Avisa quando o horário e o intervalo não comportam o limite do dia.
- **Follow-up**: liga/desliga, 1º lembrete e 2º lembrete opcional, contados da primeira mensagem (até 30 dias).
- **Mídias** (21/12/2026, só em campanha já criada, endereço `?aba=midias`):
  - explica no topo que a IA envia durante a conversa, depois que o lead responde, e que a primeira mensagem e os lembretes seguem só com texto;
  - área de enviar arquivo: arrastar e soltar ou o botão "Escolher arquivo". Aceita imagem JPG ou PNG até 5 MB, vídeo MP4, áudio MP3, OGG ou M4A e PDF até 16 MB, até 10 por campanha. O painel confere antes e o backend confere de novo pelo conteúdo;
  - ao escolher, abre "Arquivo novo" com o nome (é o que o lead vê) e "Quando a IA deve enviar" (de 5 a 300 caracteres, com uma sugestão por tipo);
  - lista com tipo, tamanho e data, e as ações Ver (prévia da imagem, do vídeo e do áudio; o PDF abre em outra aba, por link assinado de 1 hora), Editar e Tirar (pede confirmação: quem já recebeu continua com o arquivo);
  - grava na hora, fora da barra "Mudanças não salvas" da campanha.
- **Testar** com arquivos: quando a IA escolhe um, aparece "Enviaria o arquivo: Nome" e o anexo na conversa de teste. Nada sai pelo WhatsApp.
- **Conversas**: a mensagem que levou um arquivo aparece com um clipe ("Arquivo enviado: Apresentação (PDF)").
- **Testar**: o lead de teste é editável e o teste usa o roteiro que está na tela, mesmo sem salvar. As ações que a IA faria aparecem no condicional ("Passaria para você: pediu preço"). Respostas prontas para testar as travas: "Quanto custa?", "Não tenho interesse". Nada é gravado na conversa; só o custo da IA entra em `uso_ia`, marcado com a campanha, e aparece nas Medições.
- Os erros aparecem ao salvar: o painel abre a aba do primeiro erro, põe o foco no campo e marca as abas com erro. O backend confere tudo de novo.
- Mudanças sem salvar: a barra "Mudanças não salvas" fica presa no pé da tela, com Descartar e Salvar. Clicar em outro item do menu pergunta antes de sair, e fechar a aba dispara o aviso do navegador. O botão Voltar do navegador não pergunta (o roteador do painel não permite segurar essa navegação).

### 4.6 Configurações

- **WhatsApp**: um cartão por número (Programa Atlas e Axos Relatórios) com status, perfil, instância, número e o botão Reconectar (que mostra o QR code).
- **Avisos**: número pessoal do Marcos para alertas (lead quente, call agendada, número desconectado), com liga/desliga por tipo.
- **Limites globais**: teto de envios por dia somando todas as campanhas; pausa automática por bloqueio.
- **IA**: modelo (só leitura: `claude-haiku-5-5`), custo do mês e alerta de gasto. O painel mostra os custos em reais pela cotação de `VITE_COTACAO_DOLAR`, com o aviso de que é convertido (a Anthropic cobra em dólar).
- **Opt-out**: lista de telefones bloqueados, com busca e exportação. Não dá para remover pela tela, por causa da LGPD.
- **Conta**: trocar senha, sair.

Como funciona (20/12/2026):
- Rota `/configuracoes`, uma página só com atalhos para as partes (WhatsApp, Avisos, Limites, IA, Opt-out, Conta). A faixa vermelha de "número desconectado" e o item de conexão das Verificações levam para cá.
- **WhatsApp**: os cartões vêm das instâncias usadas pelas campanhas, com o estado consultado na Evolution na hora (`GET /api/whatsapp`). O perfil avisa quando não é o combinado ("Marcos | Programa Atlas"). Produto sem campanha mostra "Criar campanha".
  - **Reconectar** só aparece com o número fora do ar. O QR code vem da Evolution, vale 40 segundos e pode ser gerado de novo; junto vem o código para conectar pelo número de telefone, quando a Evolution manda. A tela confere o estado a cada 3 segundos e, ao conectar, atualiza o cartão e o menu.
  - O **modo de teste** e os números liberados aparecem no topo, só para leitura: quem define é o servidor (`NUMEROS_PERMITIDOS`).
- **Avisos**: o número pessoal do Marcos e cinco liga/desliga: lead quente ou dúvida (handoff e pergunta para o Marcos confirmar), call agendada, número desconectado, campanha pausada e mensagem fora do esperado (lead no número do outro produto, ou pedido de LGPD; quem está fora da base não gera aviso). Sem número na tela, vale o `NUMERO_AVISO` do servidor; sem nenhum dos dois, nada é avisado. Com o modo de teste ligado, a tela lembra que o aviso só sai para número liberado.
  - O aviso sai do número da campanha; o de número desconectado sai pelo outro número, uma vez por queda.
- **Limites**: teto de abordagens novas por dia somando os dois números (1 a 100, padrão 100). Respostas e lembretes não contam. Cada campanha continua com o seu limite e o aquecimento.
  - Pausas automáticas, só leitura: baixa resposta (menos de 3% depois de 50 abordagens) e número desconectado. **Pausa por bloqueio não existe**: a Evolution não avisa quando alguém bloqueia; a tela diz isso.
- **IA**: modelo (do servidor), gasto do mês em reais e o alerta de gasto em reais. O alerta guarda a cotação do dia em que foi salvo, avisa uma vez por mês no WhatsApp e não pausa nada. Uma barra mostra o gasto do mês contra o valor do alerta.
- **Opt-out**: lista com busca por número ou motivo e exportação em CSV (a lista filtrada). Mostra 50 por vez. Não dá para tirar ninguém pela tela.
- **Conta**: trocar a senha pede a senha atual (conferida antes) e a nova duas vezes, com no mínimo 10 caracteres; vai direto ao Supabase Auth. Sair encerra a sessão. Na demonstração não há senha para trocar.
- Avisos, Limites e IA salvam juntos pela barra "Mudanças não salvas" (Descartar e Salvar), com o mesmo aviso ao sair sem salvar das Campanhas. O backend confere tudo de novo e só grava o que mudou.

### 4.7 Garimpo

Construída em 20/12/2026, rota `/garimpo` (ícone de picareta no menu, depois de Campanhas); fonte CNPJ em 21/12/2026. Regras do garimpeiro em `AGENT.md`, seção 12.

- **Topo**: o que o garimpo faz em uma frase e o botão "Ver leads novos" (Leads filtrado por Novo).
- **Base da Receita Federal** (`GET /api/garimpo/servidor`): mês da base (e aviso quando a Receita já publicou um mais novo), empresas na base, quando foi atualizada, hora da rodada automática e se a base se atualiza sozinha. Botão **Atualizar a base** (`POST /api/garimpo/cnpj/atualizar`), com confirmação: cerca de 7 GB e perto de uma hora, sem custo. Durante a atualização, barra de progresso com a etapa. Se a última falhou, mostra quando e por quê. Sem base, borda dourada.
- **Google Maps** (só quando algum produto usa o Google): buscas no mês contra o teto, com barra, e se o teto aguenta até o fim do mês com o que está ligado. Sem a `GOOGLE_PLACES_API_KEY`, borda dourada e onde pôr a chave.
- Sem o backend, avisa que dá para editar mas não para rodar nem atualizar a base.
- **Um cartão por produto**, com etiqueta Ligado, Desligado ou Rodando:
  - **Rodar todo dia** (liga e desliga a rotina);
  - **Campanha que recebe os leads**, só as do mesmo produto (as pausadas aparecem marcadas). O WhatsApp é conferido no número dessa campanha;
  - **De onde vêm as empresas**: Receita Federal (CNPJ) ou Google Maps. Os campos da outra fonte ficam guardados;
  - **Estados**: os 27 em botões de liga e desliga, com os atalhos Todos, Litoral (os 17 com mar) e Limpar. O próximo estado da fila ganha um contorno dourado e aparece escrito embaixo. Na Receita, mostra quantas empresas faltam avaliar nos estados e quais já foram avaliados por completo;
  - Receita: **Atividades (CNAE)**, escolhidas numa busca por código ou nome (até 20); **Contar também a atividade secundária**; **Palavras no nome** (opcional, até 20, de 2 a 40 letras); **Empresas por dia** (10 a 500, com as avaliadas hoje). Se a base foi baixada antes do filtro, aviso para atualizar a base;
  - Google: **Termos de busca** (um por linha, até 10, de 2 a 60 letras) e **Buscas por dia** (1 a 60, com as usadas hoje);
  - **Rodar agora**: começa uma rodada em segundo plano no próximo estado. Fica desligado, com o motivo escrito, quando há mudança sem salvar, já está rodando, falta a chave (Google), falta a base ou ela não cobre o filtro (Receita), o limite do dia acabou ou todos os estados já foram avaliados.
  - Salvar e Descartar aparecem só com mudança. Para ligar, a tela exige campanha, estado e, conforme a fonte, atividade ou termo; o backend confere de novo.
- **Rodadas recentes**: as 40 últimas, da mais nova para a mais antiga: quando (e se foi automática ou pelo painel), produto, estado e fonte, buscas no Google, encontradas, **novos leads**, o que ficou de fora (fora do perfil, sem WhatsApp, sem telefone, já vistas, pediram para sair), custo da IA em reais e a situação (Terminada, Rodando, Com aviso, Falhou), com o motivo do aviso ou da falha.
- Enquanto uma rodada ou a atualização da base corre, o resumo e o histórico se atualizam a cada 5 segundos.
- Sair com mudança sem salvar pergunta antes, como em Campanhas.
- Em Leads, a ficha mostra a origem "garimpo (Receita Federal)" ou "garimpo (Google Maps)".

## 5. Componentes

Base própria e pequena em `frontend/src/componentes/ui/`, com Tailwind e os tokens. Sem biblioteca pesada de UI.

| Componente | Variantes |
|---|---|
| `Botao` | principal (dourado, texto navy), secundário (contorno `border`), perigo (contorno vermelho), fantasma; tamanhos `md` 40px e `lg` 44px (celular) |
| `Cartao` | padrão (`surface` + borda) |
| `Kpi` | número, rótulo, taxa, destaque dourado |
| `Etiqueta` | neutra, sucesso, perigo, dourada contornada |
| `Campo`, `Selecao`, `AreaTexto`, `Interruptor` | com rótulo, ajuda e erro |
| `Tabela` | ordenação, seleção, paginação, vira cartões no celular |
| `Modal`, `Folha` (celular), `Aviso` (toast) | |
| `Balao`, `LinhaEvento`, `CampoMensagem` | chat |
| `EstadoVazio`, `Esqueleto` (carregando), `ErroCarga` (com "tentar de novo") | |

O foco do teclado fica visível com contorno dourado de 2px. Todos os ícones de ação têm `aria-label`.

## 6. Estados obrigatórios em toda tela

| Estado | Como aparece |
|---|---|
| Carregando | esqueletos no formato do conteúdo (nunca tela em branco) |
| Vazio | frase curta e um botão para a ação seguinte |
| Erro | mensagem simples e o botão "Tentar de novo" |
| Sem internet | faixa no topo: "Sem conexão. Tentando reconectar." |
| Evolution desconectada | faixa vermelha no topo de todas as telas, com o botão "Reconectar" |

## 7. Dados e tempo real

- O painel fala **direto com o Supabase** (supabase-js, publishable key e RLS) para ler e editar.
- Desde 20/12/2026 o painel **só lê** o banco direto. Tudo o que grava passa pelo **backend FastAPI** (`/api/...`),
  que valida o operador e registra os eventos:
  - assumir, devolver à IA, pausar e recomeçar com a IA (`POST /api/conversas/{id}/assumir|devolver|pausar|recomecar`);
  - status e observação do lead (`PATCH /api/leads/{id}`);
  - enviar mensagem como Marcos (`POST /api/conversas/{id}/mensagens`, com as travas do modo de teste);
  - criar e editar campanha, ligar e desligar (`POST /api/campanhas`, `PATCH /api/campanhas/{id}`);
  - testar roteiro (`POST /api/campanhas/{id}/simular`, sem WhatsApp);
  - conferir e importar CSV (`POST /api/leads/importar`);
  - mover de campanha, colocar e tirar da fila (`POST /api/leads/lote`, até 1000 por pedido; o painel divide seleções maiores);
  - avisos, teto do dia e alerta de gasto (`PATCH /api/configuracoes`; a linha única `configuracoes` o painel lê direto);
  - o que só o servidor define, para mostrar (`GET /api/configuracoes/servidor`: modo de teste, números liberados, modelo);
  - números de WhatsApp e reconexão (`GET /api/whatsapp`, `GET /api/whatsapp/{instancia}/estado`, `POST /api/whatsapp/{instancia}/conectar`).
- A troca de senha é a exceção: vai do painel direto ao Supabase Auth.
- **Realtime**: `mensagens`, `conversas` e `leads` (contador de handoff e status).
- Telas leves: a lista de conversas mostra 30 por vez ("Mostrar mais"), histórico carregado ao abrir a conversa. O "não lida" fica no navegador (localStorage).

## 8. Atalhos de teclado (desktop)

| Tecla | Ação |
|---|---|
| `/` | buscar |
| `j` / `k` | próxima / anterior conversa |
| `a` | assumir conversa |
| `Esc` | fechar modal ou ficha |

## 9. Fora do painel no MVP

- Relatórios exportáveis em PDF.
- Vários usuários e permissões.
- Editor visual de fluxo de conversa.
- Tema claro (a regra da marca é só tema escuro).

## 10. Decisões em aberto do painel

- [ ] Adicionar cor de atenção/informação como camada de produto no `axos-design`?
- [ ] Endereço do painel: subdomínio (ex.: `prospector.axoshub.com`) ou caminho no `auto.axoshub.com`?
- [x] Biblioteca de gráfico: SVG próprio (20/12/2026). Só há um gráfico de barras; Recharts pesaria no pacote sem necessidade. Enviados em barra contornada e respostas em dourado sólido: o cinza e o dourado ficam parecidos demais no grafite para separar só pela cor.
- [x] Protótipo visual navegável: feito em 18/12/2026 e revisado em 19/12/2026 com a separação por produto.
