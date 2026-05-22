


![image 1](doc-images/image1.png)



**UNIVERSO – Onboarding 2.5**
**Análise Técnica**
2025.12.03

Índice


Versão, Revisões e Aprovações
**VERSÃO**

| **Versão** | **Responsável** | **Data** | **Detalhes** |
| --- | --- | --- | --- |
| 1.0 | NTT DATA | 2025.10.10 | Versão original do documento para validação e aprovação. |
| 1.1 | NTT DATA | 2025.11.17 | Atualização da arquitetura e descrição dos componentes. Atualização da secção Gestão de Identidade conforme comentários da versão 1.0. Detalha informação contida na secção Monitorização, Analítica e Comunicação. Atualizados módulos, para adequar decisões decorrentes de sessões de arquitetura. Acrescentados anexos “Códigos dos módulos” e “Propriedades recolhidas pelo Firebase”. |
| 1.2 | NTT DATA | 2025.12.02 | Atualização do desenho de arquitetura. Adicionado detalhe sobre a recolha de identificador de campanha. Adicionado detalhe sobre o correlation_id entre dados analítica digital e processual. |
| 1.3 | NTT DATA | 2025.12.03 | Atualização do desenho de arquitetura (Secção 3). Adicionado detalhe sobre a responsabilidade do Service Management na criação de conta (Secção 6.1.1.3). Atualizado o fluxo do módulo de Criação de Conta (Secção 7.12.1) |


**REVISÃO E APROVAÇÕES**

| **ÁREA** | **RESPONSÁVEL** | **DATA** |
| --- | --- | --- |
| Tecnologia | Tiago Osório (Universo) |  |
|  |  |  |
|  |  |  |


# Sumário executivo
Este documento fornece uma análise técnica abrangente do Processo Multicanal de Onboarding 2.5, com o objetivo de garantir o alinhamento entre as dimensões de produto, canal e tecnologia.
A jornada de integração é concebida como um processo modular e orientado por regras, onde os módulos e sub-módulos são sequenciados e adaptados dinamicamente com base em:
- O canal de interação (APP, WEB, Loja, Outbound);
- As características do produto selecionado;
- Entradas de dados do cliente e resultados de validação.
A análise técnica capta:
- Fluxos de dados de entrada e saída para cada módulo e sub-módulo;
- A lógica do mecanismo de regras que rege os campos condicionais, a elegibilidade e os pontos de decisão;
- Dependências de integração de sistemas com plataformas externas (Identity, CMS, SPIN, AMA, CTT, Sonae MC, entre outros);
- Considerações de segurança e conformidade, particularmente em MFA, validação de dados e gestão de consentimento;
- Mecanismos de fallback e tratamento de exceções para garantir uma jornada do cliente sem problemas, mesmo em condições de falha.
Este documento serve como um único ponto de referência para as equipas de tecnologia (arquitetura, desenvolvimento), partes interessadas no produto e analistas de negócio, garantindo a consistência na implementação em todos os canais e linhas de produtos.
# Visão geral do processo
O processo de integração segue uma estrutura modular faseada, onde os dados do cliente são progressivamente capturados, validados e enriquecidos até que a decisão final sobre a conta seja tomada.

**Princípios de Design Multicanal**
O fluxo de onboarding segue princípios que asseguram coerência, escalabilidade e adaptabilidade entre canais e produtos:
- Adaptabilidade do Canal – O conteúdo, as regras e a apresentação dos sub-módulos variam entre APP, WEB, Loja e Outbound.
- Base Única de Código – Implementação sobre uma base de frontend comum entre mobile e web, garantindo consistência funcional e redução de esforço de manutenção.
- Variabilidade Específica do Produto – Os produtos selecionados (por exemplo, cartões de crédito) apresentarão diferenças nos campos obrigatórios, alertas de recusa e limites.
- Fluxo Centrado no Cliente – O processo adapta-se dinamicamente com base nas respostas do cliente, na validação do backend e nas regras de elegibilidade.

**Módulos Principais da Jornada**
- Escolha do produto, Vantagens e condições de adesão - apresentação de opções disponíveis, com estrutura flexível para suportar novos produtos e das vantagens e condições de adesão (conteúdos dinâmicos e configuráveis por produto e canal).
- Recolha inicial de dados (Short-form) - recolha de dados essenciais e validação de contacto telemóvel via OTP.
- Informação pré-contratual - apresentação e aceitação de documentos legais, com envio por email, incluindo a validação do email de contacto via OTP.
- Fases do processo - comunicação das etapas seguintes, com estrutura modular.
- Recolha de dados adicionais (Long-form) - recolha detalhada, com campos dinâmicos e condicionais. Isto contempla o preenchimento de dados em fases distintas: dados pessoais, dados de morada, dados profissionais e dados bancários, entre outros. Consoante os canais de subscrição, possibilitam diversos mecanismos de captura de dados pessoais: manual, Chave Móvel Digital (CMD) ou OCR, com impacto nas etapas seguintes.
- Detalhes do produto - inclui a definição de Características do Produto (parâmetros como plafond e percentagem de pagamento), a Personalização do Cartão (escolha do nome a gravar, com regras de validação) e a Associação a Cartões de Fidelização (integração opcional com programas de fidelização de parceiros).
- Consentimentos - recolha de autorizações legais e de marketing, com opções - obrigatórias e facultativas.
- Prova de vida - validação biométrica via vídeo, obrigatória em contratação à distância.
- Assinatura digital - formalização do contrato.
- Upload de documentação adicional - envio de comprovativos, quando aplicável.
- Validação documental - verificação dos documentos submetidos.
- Criação de conta - ativação da conta e definição de credenciais (para novos Clientes) e correspondente ativação de funcionalidades (login, biometria, notificações, localização, entre outros).
- Recuperação de propostas - possibilidade de retomar o processo em caso de interrupção.

**Orquestração e Tomada de Decisão**
- O Motor de Decisões orquestra o fluxo, garantindo que as regras são aplicadas de forma consistente em todos os canais.
- A Lógica de Próximo Passo garante que cada passo é concluído com uma ação clara para o canal (ex.: avançar, fornecer documentos adicionais ou sair por recusa).
Esta abordagem faseada garante escalabilidade, consistência e conformidade regulamentar, além de permitir flexibilidade para desenvolver regras de negócio e requisitos de produtos sem grandes reformulações.
# Arquitetura e Componentes
A arquitetura é modular, orientada por APIs e integra múltiplos sistemas externos para validação de dados, gestão de identidade de clientes e tomada de decisões.


![image 2](doc-images/image2.png)


(Interfaces de Canal) **Componentes de Frontend**
- **Customers mobile app** (APP) - Canal de contratação à distância realizado exclusivamente pelo cliente.
- **Customers web app** (WEB / Homebanking) - Semelhante à customers mobile app, mas estendido às jornadas baseadas no browser, com suporte à contratação à distância (cliente e agentes de outbound) e contratação presencial (agentes de loja).
- **Cosmo web app** (UniPortal) - Canal, exclusivo de agentes (loja e outbound), de apoio à validação de propostas.
- **Site público** - Facilitador do acesso ao Homebanking, apresenta o estado dos pedidos de propostas e permite dar continuidade da proposta.


**Componentes Principais de Backend**
- **Onboarding BFF**
- Expõe APIs REST para consumo dos canais (APP, WEB, UniPortal) para criação e atualização de propostas.
- Implementa mecanismos de autenticação, autorização e validação de requests, garantindo consistência nos dados enviados aos processos de onboarding.
- **Onboarding Orchestrator **(Motor de Regras)
- Controlador central de processos, implementado em Appian, que gere o sequenciamento de módulos e orquestra as regras de negócio.
- Responsável pela execução do mecanismo de regras (suportado em Appian Decision Tables) e cálculo dos próximos módulos.
- Aplica lógica condicional entre módulos, garantindo consistência nas verificações de elegibilidade e validações de negócio.
- **Onboarding**
- Interage com sistemas externos através de chamadas síncronas e assíncronas.
- Responsável pela comunicação com a base de dados e pelo tratamento de erros.
- Implementa camadas de abstração de acesso a dados e caching (via Redis Cache) para otimização de performance e redução de acessos diretos ao repositório persistente.
- **Onboarding Database**
- Repositório relacional utilizado para o registo e persistência dos dados das propostas de onboarding.
- Os dados das propostas são retidos por 1 ano para fins de marketing e por mais de 6 anos para cumprimento das obrigações AML, no caso de clientes do tipo prospect.

**Mecanismos de Captura de dados pessoais**
- **Chave Móvel Digital** (CMD) – Disponível nos canais APP e WEB; preenche múltiplos campos e reduz a carga documental.
- **OCR** – Utilizado em fluxos executados por agentes de loja para digitalização de documentos de identificação.
- **Entrada Manual** – Fallback universal, sempre disponível quando os métodos automatizados falham.


**Camada de Segurança e Conformidade**
- **Autenticação Multifator** (MFA): Acionada dinamicamente quando necessário; a componente de identidade aplica a OTP por SMS/e-mail.
- **Privacidade** **de Dados** (RGPD): Minimização de dados aplicada por módulo; consentimento explícito recolhido antes do processamento.
- **Registo de Eventos (Auditoria)**: Todas as interações são registadas, através de *screen** **view** **events* via Firebase e *data **events* via Kafka, garantindo a rastreabilidade para conformidade.
# Gestão de Identidade
Um dos principais desafios identificados na versão 2.0 do processo de onboarding reside na ausência de um mecanismo que permita garantir a rastreabilidade completa do cliente ao longo de todo o seu ciclo de vida. Atualmente, não existe uma visão consolidada que acompanhe o cliente desde o momento em que inicia o processo de onboarding até à sua conversão em cliente efetivo. Essa limitação deve-se, sobretudo, à inexistência de um identificador único que represente a identidade do cliente durante todas as fases do processo, impedindo uma visão unificada do estado e da progressão do mesmo.
Para mitigar esta lacuna, propõe-se a introdução de um novo modelo de gestão de identidade, suportado pelo Identity Server, que passa a permitir a criação de identidades do tipo “Prospect”. Assim, no momento em que um utilizador inicia o processo de onboarding, é criado automaticamente um registo no Identity Server com um userId único, representando o cliente na condição de *prospect*. Este identificador é utilizado de forma transversal por todas as componentes do ecossistema — incluindo a Onboarding BFF, os canais de entrada (APP, WEB, UniPortal) e os sistemas de backoffice — assegurando a rastreabilidade e a consistência de identidade em todo o processo.
À medida que o processo evolui, todas as interações e validações (como a submissão de dados, a verificação de OTPs, a recolha documental e a criação da proposta) são associadas a esse mesmo userId. Desta forma, garante-se que todas as ações, independentemente do canal ou sistema que as execute, são auditáveis e atribuídas a uma única identidade.
Quando a proposta de onboarding é aprovada, o estado do registo correspondente no Identity Server é atualizado, promovendo o cliente do estado *prospect* para o estado *cliente*. Esta transição é transparente para os restantes sistemas, mantendo o mesmo userId e preservando a continuidade de dados e histórico.
Com esta abordagem, a solução passa a assegurar uma rastreabilidade end-to-end desde o primeiro contacto do utilizador até à sua conversão em cliente ativo, promovendo a gestão centralizada da identidade e a conformidade com os requisitos de auditoria e regulamentação. Adicionalmente, esta estratégia estabelece as bases para uma visão Customer 360, facilitando a integração com outros e garantindo a coerência e a integridade das informações do cliente em todos os domínios da organização.
# Segurança
## Onboarding BFF Authorization
A Onboarding BFF incorpora uma camada de autorização baseada em JWT (JSON Web Token), garantindo a segurança, integridade e rastreabilidade de todas as interações entre canais e serviços.
A emissão e utilização do JWT Token variam conforme o canal de origem:
- **Canais APP e WEB**
- O processo de autenticação do cliente é realizado através da validação de um OTP, associado ao NIF e ao número de telemóvel fornecidos.
- Após a validação com sucesso, é gerado um JWT Token, que será utilizado em todas as chamadas subsequentes à Onboarding BFF, assegurando a continuidade da sessão autenticada.

- **Canal UniPortal**
- Neste canal, a autenticação inicial é efetuada com base nas credenciais do agente (username e password), resultando na emissão do respetivo JWT Token de agente.
- Posteriormente, durante o processo de envio e validação do OTP do cliente, é gerado um impersonate token, o qual é associado ao token do agente.
- Este mecanismo permite que o agente atue em nome do cliente, assegurando a conformidade regulatória, a segurança da operação e a rastreabilidade completa das ações efetuadas no contexto do onboarding.
# Monitorização, Analítica e Comunicação
## Monitorização e Analítica

![image 3](doc-images/image3.png)

Legenda: diagrama de tracking de dados – ver MIRO
A solução de onboarding 2.5 expande o footprint multicanal existente na 2.0 — hoje suportado pela App Mobile em React Native com Expo e pelo UniPortal em React com Next.js — acrescentando um canal Web, obtido por export dos ecrãs móveis para React Native Web com Expo. Esta evolução exige reforço da observabilidade end-to-end e a consolidação da analítica como capability transversal, mantendo a coerência taxonómica de eventos e a rastreabilidade de jornadas independentemente do ponto de entrada.
No domínio da analítica de navegação, preservamos o padrão dual de instrumentação já adotado na 2.0: todos os page views e screen views continuam a ser capturados nos frontends e enviados, em paralelo, para Firebase Analytics e para Azure Application Insights. A mudança estrutural em 2.5 é a inversão da fonte primária de analytics: a equipa de data passa a considerar o Firebase como source of truth. Para tal, será ativado o export nativo de eventos GA4 para BigQuery e estabelecida a ingestão contínua em Databricks. Os canais UniPortal e Web tratam os page views a partir de alterações de rota (Next.js) e do adapter Web da camada de tracking comum (React Native), enquanto o Mobile dispara screen_view em eventos do sistema de navegação.
A monitorização operacional permanece ancorada em Azure Application Insights como APM de referência, cobrindo métricas de disponibilidade, latência, taxa de erro, dependências e exceções para frontends e serviços.
Para a analítica de dados de formulários, o Onboarding 2.5 introduz um padrão orientado a eventos em que o Onboarding Orchestrator publica, em Kafka, os inputs relevantes submetidos em cada módulo e os outputs produzidos após avaliação, incluindo decisão, razões, e próximo passo do fluxo. Estes streams são ingeridos por Databricks via conector Kafka.
A pipeline de dados fica, assim, bipartida mas convergente:
- para navegação, os eventos fluem de Firebase para BigQuery e daí para Databricks, onde são normalizados e servidos a consumidores analíticos;
- para formulários, os eventos fluem de Kafka para o Databricks.
O Application Insights mantém-se como pilar de observabilidade operacional e como fonte secundária de navegação, útil para correlação técnica, não para reporting de negócio.
### Tracking do Utilizador
O processo acompanha o utilizador desde o momento em que é identificado como **potencial cliente** até se tornar um **cliente ativo**, garantindo rastreabilidade e integração contínua entre os vários sistemas envolvidos.
**Etapas de Evolução**
**Potential Customer → Prospect → Cliente** - A jornada segue uma progressão lógica entre estágios, refletindo o grau de envolvimento e maturidade do utilizador no funil de conversão.
**Interações e Tracking Digital**
As **interações iniciais** do utilizador - como visitas (screen views) ou submissões de formulários - são capturadas através de **ferramentas de tracking digital** (Firebase Analytics e Kafka).
Cada ação é associada a um **identificador temporário** – para potenciais clientes – e um **identificador único (userId)**, criado no início do processo de onboarding, permitindo o **acompanhamento transversal da experiência** ao longo de diferentes canais e dispositivos.
**Integração Frontend e Backend**
O **frontend** estabelece a **ponte com os sistemas de backend**, assegurando um **mecanismo unificado de autenticação e tracking**.
Este modelo garante consistência entre a experiência do utilizador e os processos internos de gestão e análise.
**Conversão e Gestão de Dados**
Após a conversão do prospect em cliente, os **dados do utilizador são integrados nos sistemas corporativos**, nomeadamente:
**ODS** e **Service Management** para centralização operacional;
**CRM** e **sistemas de fidelização**, que suportam a gestão da relação e a ativação de campanhas de retenção e valor acrescentado.
#### AppsFlyer
A **AppsFlyer** funciona como a **solução de Deep Linking e atribuição de campanhas**, responsável por direcionar o utilizador para os canais digitais corretos (web ou mobile app) a partir de campanhas de marketing, notificações ou comunicações externas.
Permite o **redirecionamento contextual** com base em parâmetros incluídos nos links das campanhas (UTMs e outros identificadores).
Os **parâmetros de campanha (UTMs)** são automaticamente **enviados para o Firebase Analytics**, garantindo a rastreabilidade das origens de tráfego e das ações associadas.
Um **identificador UTM (a definir)** será enviado via Onboarding BFF, assegurando que este parâmetro fica disponível para consumo pelo Onboarding Orchestrator e registado na Onboarding Database. Esta abordagem viabiliza decisões dinâmicas, segmentação avançada e personalização de journeys com base no contexto da campanha.
Esta integração é essencial para correlacionar eventos de marketing com a **atividade do utilizador no ecossistema digital**, contribuindo para a análise de performance e otimização de campanhas.
#### Identity Server
O **Identity Server** é o **sistema central de gestão de identidades**, responsável pela criação, autenticação e gestão do ciclo de vida dos utilizadores.
Permite a **criação de utilizadores do tipo prospect**, ainda antes da conclusão do processo de adesão formal.
No momento da **aprovação da proposta e conversão**, o utilizador passa a ter o perfil de **cliente ativo**, mantendo o mesmo identificador.
É nesta camada que é gerado e mantido o **userID**, elemento-chave para a **rastreabilidade integral da jornada** - desde a fase de potencial cliente até às interações pós-conversão.
#### Service Management
O **Service Management** é a **plataforma de suporte operacional** que centraliza a gestão e consulta de dados de subscrições de clientes ativos.
Permite a **verificação da existência de conta digital** associada a um determinado **userID**.
Facilita o acesso às **subscrições e serviços associados ao cliente**.
Atuará como sistema central para o registo de novas contas. No momento de criação de uma nova subscrição, é responsável por orquestrar e propagar os dados necessários para sistemas como Mambu, ODS, MPE, entre outros.
### Tracking de Analítica Digital
A camada de **Analítica Digital** é responsável por recolher, consolidar e disponibilizar informação sobre o **comportamento do utilizador nos canais digitais** e o **desempenho das campanhas de marketing**. Esta componente complementa o tracking processual e fornece a base para decisões orientadas por dados no contexto de otimização de experiência e performance comercial.
O principal objetivo desta camada é **fornecer visibilidade transversal sobre o comportamento dos utilizadores**, permitindo:
Identificar **padrões de navegação e interação** nos diferentes canais (App, Web).
Monitorizar **taxas de abandono** em etapas críticas do processo de onboarding.
Avaliar **taxas de conversão**, desde o primeiro contacto até à conclusão da proposta.
Medir a **eficácia das campanhas digitais** (origem, canal, formato, UTM).
Correlacionar métricas de comportamento com dados operacionais (propostas, aprovações).
Assegurar a **rastreabilidade ponta-a-ponta** através de um correlation_id consistente: inicialmente alinhado com o identificador da campanha, e, após a criação da proposta, transicionado para o respetivo proposalId, garantindo continuidade analítica ao longo de toda a jornada.
A **implementação dos eventos de analítica** será realizada de acordo com as especificações definidas no documento da DBI  (Universo_Onboarding2.5_Datalayer_Documentação.pdf), que estabelece o **modelo de dados, nomenclatura e estrutura da Datalayer**, assegurando consistência na recolha e integração de eventos entre plataformas.


![image 4](doc-images/image4.png)


![image 5](doc-images/image5.png)



#### Firebase Analytics
O **Firebase** é a plataforma central para recolha e análise de **dados de uso de aplicações**, integrando métricas de comportamento, performance técnica e experiência do utilizador.
Principais indicadores:
**Utilização e Engagement**
**DAU / MAU (Daily/Monthly Active Users):** número de utilizadores ativos por dia e por mês.
**Sessões e duração média:** frequência de acesso e tempo médio gasto na aplicação.
**Retenção de utilizadores:** percentagem de utilizadores que regressam após 1, 7 e 30 dias.
**Screen views:** registo detalhado das interações dentro da aplicação.
**Funis de conversão (funnels):** etapas percorridas até à conclusão de metas (ex.: onboarding completo).
#### Google Analytics 4 (GA4)
O **GA4** complementa o Firebase, fornecendo uma visão integrada de **comportamento e marketing** em ambientes Web e App. Adota o mesmo modelo de dados baseado em eventos, mas com foco na jornada de conversão e análise multicanal.
Principais indicadores:
**Comportamento do Utilizador**
Sessões, utilizadores novos e recorrentes.
Taxa de envolvimento (engagement rate) e tempo médio de sessão.
Análise de navegação entre ecrãs/páginas (paths analysis).
**Conversão e Marketing**
Conversões configuradas (ex.: registo concluído, pedido submetido).
Atribuição multicanal — identificação das origens e campanhas que geram conversões.
ROI e ROAS (*Return on Ad Spend*).
Funis de conversão e taxa de abandono por etapa.
**Origem e Segmentação**
Geolocalização, dispositivo, sistema operativo e idioma.
Canal de aquisição (orgânico, pago, social, email, referral).
Segmentos personalizados (ex.: utilizadores que abandonam antes da conclusão do onboarding).
#### Application Insights
O **Application Insights** (App Insights) é uma solução da Azure voltada para monitorização técnica e diagnóstico de aplicações Web, APIs e serviços backend (.NET, Azure Functions, etc.).
Principais indicadores:
**Telemetria e Performance**
Tempo médio de resposta de requests e dependências (APIs, bases de dados, integrações).
Latência média e throughput de chamadas.
**Utilização**
Número de utilizadores e sessões únicas.
Páginas ou ecrãs mais visitados.
**Diagnóstico e Insights**
Correlation IDs e traces detalhados de chamadas.
Detecção proativa de anomalias e falhas em tempo real.
#### Meta / Google Ads / Analytics
As plataformas **Meta Ads** e **Google Ads / Analytics** suportam a **avaliação da performance das campanhas digitais**, permitindo análise de:
**Conversões e atribuição** entre canais pagos e orgânicos.
**Remarketing** e personalização de audiências com base em eventos capturados (via GA4 / Firebase).
**Métricas de performance de campanhas:** impressões, cliques, CTR, custo por aquisição e retorno por canal.
Estas integrações garantem a ligação entre **analítica de marketing** e **dados de comportamento** capturados nos canais digitais.
#### BigQuery
O **BigQuery** atua como **repositório central de eventos analíticos**, recebendo dados provenientes do **Firebase Analytics** e **Google Analytics 4**.
Permite **armazenamento escalável** e **consultas analíticas de alto desempenho** sobre grandes volumes de eventos.
É utilizado para **modelação avançada de dados**, integração com **Databricks / Fabric** e para a criação de **data products analíticos**.
Suporta **integrações com ferramentas de machine learning** para previsão de conversões e segmentação comportamental.
#### Databricks
O **Databricks** é a camada de **processamento e gestão de dados** que unifica informação operacional e comportamental.
Recebe **eventos do Kafka**, consolidando informação transacional e analítica.
Processa dados de **comportamento, status de propostas, e KPIs de onboarding**.
Gera **datasets e data products analíticos** consumidos por ferramentas de reporting e dashboards executivos.
Suporta **pipelines de integração contínua** com Fabric e Power BI.
#### Microsoft Fabric e Power BI
O **Microsoft Fabric**, em conjunto com o **Power BI**, constitui a **camada de consumo e visualização** de dados analíticos e operacionais.
Consome datasets provenientes do Databricks.
Permite a criação de **relatórios operacionais e executivos**, agregando indicadores de onboarding, conversão, comportamento e performance.
Suporta **dashboards interativos** que proporcionam uma visão 360º da jornada do utilizador e do desempenho das campanhas.
Garante **gestão e segurança de dados corporativos**, com controlo de acesso por perfil e domínio funcional.
### Tracking do fluxo processual
O tracking do fluxo processual garante a rastreabilidade completa das interações do utilizador durante o processo de onboarding, desde o primeiro contacto até à criação efetiva da conta. Através da integração entre os diferentes sistemas e camadas de dados, assegura-se uma visão unificada do estado e evolução de cada proposta.
**Interação e Submissão**
O **utilizador interage com um canal digital ou físico** (*App, Web ou Loja*).
Os **dados submetidos durante o processo de onboarding** são processados pela **Onboarding BFF**, que atua como camada de integração entre o canal e os sistemas de backend.
**Orquestração e Emissão de Eventos**
A Onboarding BFF envia os dados para o **Onboarding Orchestrator (Appian)**, responsável pela **gestão do fluxo de negócio e regras de decisão**.
Tanto no **input como no output** do fluxo processual em Appian, são **gerados eventos** que são publicados no **Kafka**, assegurando a propagação em tempo real para os sistemas consumidores.
**Distribuição e Consumo de Dados**
Cada evento publicado no **Kafka** é transmitido para:
**Databricks**, para fins de **análise e monitorização operacional**;
**Marketing Cloud**, para **ativação de comunicações personalizadas** e acompanhamento do ciclo de conversão.
Os **dados consolidados** são posteriormente armazenados no **Data Lake / Microsoft Fabric**, onde são disponibilizados para exploração analítica em **Power BI**.
**Dados Capturados**
O conjunto de dados recolhidos durante o processo inclui, entre outros:
ID do utilizador (userID)
ID da proposta
Fonte de captação (canal de origem)
Canal(is) de onboarding
Momento / Estado da proposta
Data e hora da interação
Outros atributos a definir no “Contrato de Dados”, conforme alinhamento entre equipas de negócio e tecnologia.
#### Fontes de Origem/ Captação
As **fontes de captação** representam os pontos de entrada iniciais do utilizador no ecossistema digital, servindo de origem para o início do processo de onboarding.
Estas fontes incluem:
**Social Media Campaigns:** plataformas como *Instagram, **LinkedIn**, YouTube*, entre outras, utilizadas para campanhas de awareness e conversão.
**Display Campaigns:** campanhas pagas em redes como *Google Ads* e *programmatic media networks*.
**Owned Media:** canais próprios, como *newsletter, **email** marketing, SMS e website institucional*.
**Search:** tráfego orgânico ou pago proveniente de motores de busca (*Google, Bing, etc.*).
**Outbound Campaigns (IC):** campanhas de contacto direto iniciadas por equipas comerciais ou de inside sales.
Cada fonte de origem é rastreada através de parâmetros de campanha (UTMs), permitindo a identificação da proveniência e eficácia de cada interação.
#### Canais – Pontos de contacto diretos com o utilizador
Os **canais** são os pontos de contacto através dos quais o utilizador interage diretamente com a organização para iniciar ou prosseguir o processo de onboarding.
Incluem **aplicações móveis, websites e pontos físicos (lojas)**.
Estes canais **capturam interações e dados submetidos pelo utilizador** e enviam-nos para a **Onboarding BFF / Orquestrador**.
Paralelamente, **alimentam as plataformas de tracking e dados** (como *SQL Server, Kafka, **Databricks*), assegurando consistência e continuidade na jornada digital.
São também a base para **monitorização de performance e otimização de experiência** através da recolha contínua de eventos.
#### Onboarding BFF e Orquestrador
A **Onboarding BFF** e o **Orquestrador** constituem a **camada lógica central** do processo de onboarding.
Principais responsabilidades:
**Orquestração de fluxos:** coordenam as diferentes etapas e módulos (ex.: *short-**form**, **long-form**, consentimentos, assinatura digital*).
**Registo e rastreabilidade:** cada passo do processo é **registado e publicado como evento** para permitir tracking granular da jornada do utilizador.
**Integração bidirecional:** asseguram a **comunicação entre os canais de entrada e as bases de dados (SQL Server)**.
**Publicação de eventos em tempo real:** emitem mensagens para o **Kafka**, garantindo a propagação imediata para os sistemas consumidores (*Databricks**, Marketing **Cloud*).
Esta camada é o ponto de controlo e consistência operacional de todo o fluxo processual.
#### SQL Server
O **SQL Server** é a **base de dados transacional** que suporta o armazenamento e consolidação dos dados operacionais do processo de onboarding.
Regista em **tempo real** os **dados submetidos nas propostas**, os **inputs dos formulários** e os **estados intermédios do processo**.
Mantém um **histórico estruturado** com propostas finalizadas, métricas e decisões, servindo de base para reporting operacional.
Atua como **repositório de consistência**, garantindo integridade de dados e suporte a reprocessamento em caso de falhas de integração.
#### Kafka
O **Kafka** é a **plataforma de streaming de eventos em tempo real** que assegura a comunicação entre os sistemas de negócio e as plataformas de dados e marketing.
Atua como **canal de integração do Orquestrador** com os destinos analíticos (*Databricks*) e de comunicação (*Marketing **Cloud*).
Permite **rastrear e acionar campanhas automaticamente**, suportando casos de uso de marketing reativo, alertas operacionais e análises comportamentais.
Garante **escalabilidade e fiabilidade** no transporte de dados entre componentes heterogéneos.
## Comunicação
A componente de comunicação com o cliente no contexto do processo de onboarding será suportada pela plataforma Salesforce Marketing Cloud (SFMC), que assume o papel de orquestrador de campanhas, notificações e interações multicanal.
O modelo de integração ainda se encontra em fase de definição, sendo consideradas duas abordagens alternativas:
**Integração via Kafka**
- Nesta abordagem, o Marketing Cloud consome diretamente os eventos publicados no Kafka, que representam o estado e as transações do processo de onboarding (por exemplo: início de onboarding, dados pessoais preenchidos, contrato assinado).
- O SFMC atuaria como consumidor dos tópicos relevantes, processando os dados em tempo real para personalização das comunicações e ativação das journeys correspondentes.
- Esta opção garante baixa latência e maior alinhamento com uma arquitetura event-driven, potenciando a escalabilidade e a rastreabilidade da informação.
**Integração via Data Team (Transformação e Push de Dados)**
- Alternativamente, a equipa de Data poderá assumir a responsabilidade de extrair, transformar e carregar (ETL) os dados relevantes para o Marketing Cloud, com base nos eventos publicados no Kafka.
- Neste cenário, o fluxo de dados seria mediado por pipelines controlados pela equipa de Data, assegurando o tratamento, enriquecimento e conformidade dos dados antes do envio ao SFMC.
- Esta opção permite um maior controlo sobre a qualidade e integridade dos dados, embora possa introduzir alguma latência adicional no processo de comunicação.
Independentemente da abordagem selecionada, não se prevê a criação de uma componente autónoma de comunicação fora da arquitetura existente.
# Módulos
## Módulo – Escolha do produto, Vantagens e Condições 
### Escolha do produto
O módulo de escolha do produto tem como propósito permitir ao utilizador visualizar e selecionar os produtos Universo de forma intuitiva e acessível.
#### Orquestração do fluxo
N/A
#### Diagrama de sequência
N/A
#### Notas adicionais
**Fase 1**
- **Cartão Universo +** (antigo Universo), disponível em todos os canais
- **Cartão Cosmo** (antigo BKCF Gold), disponível apenas em App, Web e Outbound
- **Cartões Co-branded** (Vodafone, FC Porto), disponível apenas em App, Web e Outbound
**Fase 2**
- **Universo Store Pay**, disponível apenas no UniPortal
**Fase 3**
- **Crédito Universo **(Crédito Pessoal, Crédito Consolidado, entre outros)
#### Onboarding BFF Endpoints
##### Dictionaries / ServiceProducts

| URL | **/api/v3/dictionaries/serviceproducts** |
| --- | --- |
| Request method | **GET** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Tipo de Produto | serviceProductType | string | query | Y |
|  | pageIndex | number | query | N |
|  | pageSize | number | query | N |
| Return parameters | Parameter name | Data type |
| Return success object | data | ServiceProductsResponse |


### Vantagens e condições de adesão
O módulo Vantagens e condições de adesão permite visualizar as vantagens e condições do produto previamente selecionado pelo cliente.
#### Orquestração do fluxo
N/A
#### Diagrama de sequência
N/A
#### Notas adicionais
- CMS de base Umbraco com o conteúdo definido para as Stories.
- A equipa de Marketing cria o produto e as respetivas condições e vantagens e depois a equipa de IT adiciona o ID do conteúdo ao Service Management.
#### Onboarding BFF Endpoints
##### Product Content

| URL | **/api/v3/content/item/{itemId}** |
| --- | --- |
| Request method | **GET** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Identificador do conteúdo | contentId | string | path | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | TBD |


## Módulo – Recolha inicial de dados (Short-form)
### Short Form - Passo 1
O Short-form – Passo 1, permite a identificação do cliente através do NIF e Nº de telemóvel.
#### Orquestração do fluxo
##### Fluxo
**Onboarding BFF**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento Regras de Campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Verificação da existência do utilizador**
- Confirmar se o utilizador já existe no Identity, através da combinação de NIF e Nº de telemóvel.
- Se a combinação NIF e Nº de telemóvel não existir, o utilizador é criado e avança para o passo 3.
- Se o NIF existir com outro Nº de telemóvel, é obtido o utilizador com o NIF introduzido e avança para o passo 3.
- **Envio de OTP SMS**
- Proceder ao envio de OTP por SMS, para permitir a verificação do Nº de telemóvel, associado ao utilizador do Identity.
- Se validação de OTP executada com sucesso, avança para o passo 4.
- Se validação de OTP falhar, aplica regras atuais de validação de MFA e termina fluxo.
- Se cliente indicar que não tem acesso ao Nº de Telemóvel, registado no Identity, termina o fluxo e encaminha cliente para o apoio ao cliente.

**Onboarding Orchestrator**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento Regras de Campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Verificação da existência de cliente e/ ou subscrições ativas:**
- Validar através de chamada ao Service Management se existe algum cliente ativo, associado ao userId do Identity, bem como se tem alguma subscrição ativa do produto que está a subscrever
- Se cliente ativo e subscrição ativa igual a produto a subscrever, avança para passo 7 (estado recusada).
- Se cliente ativo e produto a subscrever não existe nas subscrições do cliente, avança para o passo 6.
- Se cliente não existe, avança para passo 6.
- **Verificação da existência de uma proposta ativa, associada ao userId:**
- Se existir uma proposta ativa, avançar para o passo 8.
- Se não existir uma proposta ativa, avançar para o passo 7.
- **Criação de proposta**
- Inserir uma nova proposta na base de dados (Cosmos DB) Onboarding SQL, associando o userId do Identity e os dados de entrada validados.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta criada (ou já existente) e a informação sobre o próximo módulo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo OK | SHORT_FORM_S2 |
| NIF já existe associado a cliente e/ou subscrição no Service Management | REFUSE |

#### Diagrama de sequência

![image 6](doc-images/image6.png)

#### Notas adicionais
A proposta é criada no passo 1 do Short-form, após verificação do Nº de Telemóvel através de OTP SMS.
Na informação do MFA/OTP terá de ser devolvido o valor indicativo do tempo restante para validar o código.


#### Onboarding BFF Endpoints
##### Create proposal

| URL | **/api/v3/proposals** |
| --- | --- |
| Request method | **POST** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Produto | productCode | string | query | N |
| Request object | shortFormStepOne | ShortFormStepOneRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### Short Form - Passo 2
O Short-form – Passo 2, recolhe informação adicional de identificação pessoal e dados de rendimento do cliente, necessários para a continuação do processo de Onboarding.
#### Orquestração do fluxo
##### Fluxo
**Onboarding BFF**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento de Regras de campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).

**Onboarding Orchestrator**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento de Regras de campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo OK | PRECONTRACT_INFO |

#### Diagrama de sequência
N/A
#### Notas adicionais
N/A
####  Onboarding BFF Endpoints
##### Update proposal – Short-form, step 2

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Identificador da proposta | proposalId | string | path | Y |
| Request object | shortFormStepTwo | ShortFormStepTwoRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Informação pré-contratual
### Informação pré-contratual
O módulo Informação pré-contratual tem como objetivo garantir que o cliente tem acesso à documentação legal do produto selecionado, compreende os seus termos e autoriza as consultas legais necessárias antes de prosseguir com a adesão.
#### Orquestração do fluxo
##### Fluxo
**Onboarding BFF**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento de Regras de campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Envio de OTP Email**
- Proceder ao envio de OTP por Email, para permitir a verificação do E-mail do cliente.

**Onboarding Orchestrator**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento de Regras de campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Envio de informação pré-contratual**
- Enviar a documentação pré-contratual para o E-mail do cliente.
- **Verificação de elegibilidade**
- Validar critérios de elegibilidade de acordo com o produto selecionado (consultar documento de Critério de Elegibilidade correspondente):
- Cartão Universo+: Requisitos Onboarding 2.5 - Critérios de Elegibilidade Universo.xlsx
- Co-branded e COSMO (ex-gold): TBD
- Consultar Scoring de acordo com o produto selecionado e o canal:
- Co-branded e COSMO (ex-gold): 
- APP: Universo_Alertas e Motivos de recusa_v5.0 - UC APP.xlsx
- UniPortal: Universo_Alertas e Motivos de recusa_v5.0 - UC Store.xlsx
- Consultar Listas públicas (consultar documento de Consultas e Regras AITISI)
- Validar CRC DISS (ver Regras de negócio)
- Outros processos
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Módulo** |
| --- | --- |
| Verificação de elegibilidade OK e Canal = ‘APP\|WEB\|LOJA’ | LONG_FORM_START |
| Verificação de elegibilidade OK e Canal = ‘OUTBOUND’ | LONG_FORM_DATA_COLLECT |
| Verificação de elegibilidade NOK | REFUSE |

#### Diagrama de sequência

![image 7](doc-images/image7.png)

#### Notas adicionais
**Formato do nome do documento**: [NºProposta]_[Data]_[Documento]_[Produto]
- [NºProposta] – número da proposta (ex.: 100000527)
- [Data] – data do momento da geração do documento, no formato YYYYMMDD
- [Documento] – tipologia da documentação:
- **“FIN”**, documento da Ficha de Informação Normalizada
- **“condicoesgerais”**, documento de Condições Gerais de Utilização do Produto
- “**informacoescomissoes**”, documento de Informação de Comissões
- **“politicaprivacidade”, **documento da política de privacidade
- “**condicoesfidelizacao_cnt**”, documento de Condições Gerais do Programa de Fidelização Continente (relativamente ao produto Universo+)
- “**condicoesfidelizacao_wrt**”, documento de Condições Gerais do Programa de Fidelização Worten (relativamente ao produto Universo +)
- [Produto] – produto que o cliente está a contratualizar
**Identificação de Intermediário de Crédito (IC)**
- O documento da FIN tem de apresentar dados do IC, nomeadamente:
- Denominação
- Endereço
- Contactos
- Tipo de Intermediário
- Canal de adesão
**Regras de CRC DISS**
- Clientes com outro produto Universo e com conta ativa (“00” ou “01”) ou (Novos Clientes), i.e. Clientes sem produtos Universo ou com conta “final” (“03”), tem de se consultar a informação da CRC mais atual.
**Comunicação de recusa**
- Se o resultado da verificação de elegibilidade resultar em Recusa da proposta, no momento de cálculo do próximo módulo deverá ser enviado um SMS para o cliente e uma comunicação no frontend, com o motivo da recusa.
**Verificação de elegibilidade**
- Os processos de verificação de elegibilidade devem ser executados, se possível, em paralelo.
- Após um tempo de execução igual ou superior a 30 segundos, o motor de regras deverá avançar para o passo de cálculo do próximo módulo, continuando o passo de verificação de elegibilidade a correr em background.
**Cálculo do próximo módulo**
- Se próximo módulo igual a LONG_FORM_START, deverão ser identificadas quais as fases do Long-form, tendo por base o produto selecionado. A informação das fases deverá ser enviada na resposta da API.
- No caso do Cartão Universo + existirão as fases:
- Recolha de dados
- Detalhe do produto
- Consentimentos
- Assinatura


#### Onboarding BFF Endpoints
##### Update proposal – Precontractual information

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | preContractualInfo | PrecontractualInfoRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Fases do processo
### Fases do Processo
O módulo Fases do Processo tem como propósito informar o cliente das próximas fases do processo de Onboarding. É de notar que as fases variam por produto.
#### Orquestração do fluxo
##### Fluxo
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Canal = ‘APP\|WEB’ ou (Canal = ‘LOJA’ e Tipo de documento de identificação = ‘Cartão de Cidadão’) | LONG_FORM_DATA_COLLECT |
| Canal = ‘LOJA’ e Tipo de documento de identificação <> ‘Cartão de Cidadão’ | LONG_FORM_PERSONAL_DATA |

#### Diagrama de Sequência
N/A
#### Notas adicionais
**Determinação dos métodos de recolha de dados pessoais**
- Se Canal = LOJA, então CMD e OCR
- Se Canal = APP ou Canal = WEB ou Canal = OUTBOUND, então CMD e MANUAL


#### Onboarding BFF Endpoints
##### Update proposal – Process start

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Recolha de dados adicionais (Long-form)
### Métodos de Captura de dados pessoais
O sub-módulo de Captura de Dados Pessoais permite aos intervenientes escolher qual o método que pretende usar para preencher os dados pessoais. Os métodos disponíveis dependem do canal.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- **Envio de SMS**
- Se o método de captura escolhido for CMD e o canal for Loja ou Outbound, enviar um SMS para o cliente com um tinyURL, para que o cliente possa executar o serviço da CMD, no seu dispositivo móvel, através da APP ou Web.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Método de Captura = ‘CMD’ | LONG_FORM_CMD |
| Método de Captura = ‘OCR’ | LONG_FORM_OCR_{provider} |
| Método de Captura = ‘MANUAL’ | LONG_FORM_PERSONAL_DATA |

#### Diagrama de Sequência
N/A
#### Notas adicionais
**Retorno de dados**
- Se Método de Captura = OCR, devolver dados de invocação de SDK de OCR (token e guid).

#### Onboarding BFF Endpoints
##### Update proposal – Capture methods

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | longFormCaptureMethod | LongFormCaptureMethodsRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### Chave Móvel Digital
O sub-módulo da Chave Móvel Digital permite ao cliente obter os seus dados pessoais e de morada.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento de Regras de campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo OK | LONG_FORM_PERSONAL_DATA |

#### Diagrama de Sequência
N/A
#### Notas adicionais
N/A
#### Onboarding BFF Endpoints
##### Update proposal – CMD data

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | longFormCmd | LongFormCmdRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### OCR
O sub-módulo de OCR permite aos agentes, exclusivamente através do canal Loja, obter os dados pessoais através da leitura do cartão de cidadão.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento de Regras de campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Obtenção de dados pessoais**
- Se OCR da Multicert, invocar serviço de backend de obtenção dos dados pessoais lidos pelo SDK
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo OK | LONG_FORM_PERSONAL_DATA |

##### Diagrama de Sequência
N/A
#### Notas adicionais
N/A
#### Onboarding BFF Endpoints
##### Update proposal – OCR data

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | longFormOcr | LongFormOcrRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### Dados Pessoais
O sub-módulo de Dados Pessoais tem como propósito a recolha dos dados adicionais do Cliente que não foram incluídos no short-form. 
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento de Regras de campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Invocação assíncrona de serviço da AMA**
- Se o campo Nº Segurança Social estiver preenchido, deverá ser invocado o serviço da AMA, que no Onboarding 2.0 é invocado no fluxo de Scoring.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo OK | LONG_FORM_ADDRESS |

#### Diagrama de Sequência
N/A
#### Notas adicionais
**Resposta da invocação ao serviço da AMA**
- Registar na base de dados Onboarding SQL o resultado da invocação ao serviço da AMA, bem como a(s) entidade(s) patronais.


#### Onboarding BFF Endpoints
##### Update proposal – Personal data

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | longFormPersonalData | LongFormPersonalDataRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### Morada
O sub-módulo morada tem como propósito obter os dados de morada do utilizador.
O preenchimento dos dados pode ser realizado de 3 formas distintas:
- Pré-preenchimento com os dados obtidos a partir da invocação da CMD;
- Através de chamada à API dos CTT, indicando o código postal;
- Preenchimento/ alteração manual dos dados.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo OK | LONG_FORM_PROFESSIONAL_DATA |

#### Diagrama de Sequência
N/A
#### Notas adicionais
**Campos de entrada**
- Deverá ficar registado qual foi o método de preenchimento de dados:
- CMD – preenchimento por Chave Móvel Digital
- CTT_API – preenchimento por consulta da API dos CTT
- MANUAL – consulta através da API dos CTT, mas o utilizador alterou os valores manualmente
**Retorno de dados**
- Enviar Nome e NIF da(s) entidade(s) empregadora(s), se a invocação ao serviço da AMA, iniciado após a submissão dos dados do módulo de dados pessoais, tiver terminado e devolvido dados.
#### Onboarding BFF Endpoints
##### Update proposal - Address

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | longFormAdress | LongFormAddresssRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### Dados Profissionais
O sub-módulo de Dados Profissionais tem como propósito a recolha dos dados profissionais do cliente.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Verificação de elegibilidade**
- Validar critérios de elegibilidade de acordo com o produto selecionado (cf. Consultas e regras_aitisi. VI.xlsx):
- Cartão Universo: Requisitos Onboarding 2.5 - Critérios de Elegibilidade Universo.xlsx
- Co-branded e COSMO (ex-gold): 
- Consultar Scoring de acordo com o produto selecionado e o canal (cf. 202506_Onboarding2.5_Universo_AMA_Alertas e Motivos de recusa_v1.0.xlsx):
- APP: Universo_Alertas e Motivos de recusa_v5.0 - UC APP.xlsx
- Loja: Universo_Alertas e Motivos de recusa_v5.0 - UC Store.xlsx
- Consultar Listas públicas (cf. Consultas e regras_aitisi. VI.xlsx)
- Validar CRC DISS (ver Regras de negócio)
- Validar DCS AML (ver Regras de negócio)
- Outros processos
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Verificação de elegibilidade OK | LONG_FORM_BANK_DATA |
| Verificação de elegibilidade NOK | REFUSE |

#### Diagrama de Sequência

![image 8](doc-images/image8.png)

#### Notas adicionais
**Comunicação de recusa**
- Se o resultado da verificação de elegibilidade resultar em Recusa da proposta, no momento de cálculo do próximo passo deverá ser enviado um SMS para o cliente, com o motivo da recusa.
**Verificação de elegibilidade**
- Os processos de verificação de elegibilidade devem ser executados, se possível, em paralelo.
- Após um tempo de execução igual ou superior a 30 segundos, o motor de regras deverá avançar para o passo de cálculo do próximo passo, continuando o passo de verificação de elegibilidade a correr em background.
**Regras de Negócio**
**AMA**
- Se consulta à AMA concluída com sucesso (ResultCode = “0” e ProfessionalSituation = “A”): 
- Campos “Nome da entidade empregadora/ NIF entidade empregadora” aparecem pré-preenchidos e editáveis
- Campo “CAE Entidade empregadora”: manter regras cf. Onboarding 2.0 (campo opcional, não editável e pré-preenchido sempre que possível com base no “Nome da entidade empregadora/ NIF entidade empregadora” escolhido pelo Cliente)
- Se consulta à AMA não for concluída com sucesso (ou porque ResultCode <> “0” ou ProfessionalSituation <> “A” ou porque não tivemos resposta da AMA ou porque ainda não consultamos a AMA): 
- Campos “Nome da entidade empregadora/ NIF entidade empregadora” aparecem para o Cliente preencher **(**cf. Onboarding 2.0)
- Campo “CAE Entidade empregadora”: manter regras cf. Onboarding 2.0 (campo opcional, não editável e pré-preenchido sempre que possível com base no “Nome da entidade empregadora/ NIF entidade empregadora” indicados pelo Cliente)

**DCS AML: Regras (Overview macro)**
Contexto:
- A consulta à DCS AML determina:
- Campos a pedir ao Cliente 
- Documentos a exigir ao Cliente
- Decisão a comunicar ao Cliente
- A consulta à DCS AML deve ser assíncrona sempre que possível
Detalhe:
- Categorias da DCS AML (*) determinam Decisão (Recusa ou Sucesso) **(cf. Onboarding 2.0)**
- Risco AML (“RAML”) pode variar entre 1 e 5 e pode ter impacto nos documentos solicitados ao Cliente
- Nível de hierarquia entre Categoria vs RAML -> Categoria “ganha”. Exemplo:
- Se Categoria = Panama Papers e RAML = 4 -> Decisão = Recusa
- Se a consulta à DCS AML falha, a proposta passa para Regime/ KYC Completo por default
- RAML = Risk (ver Logs 2, em ***Anexo 6.2.2***)
- DCS-AML é chamada em várias fases do fluxo de adesão (para mais detalhe: ler requisitos), nomeadamente:
- Long-form
- Validação documental
- Se DCS AML determinar alguma alteração de ponto de vista de documentos/ campos a solicitar ao Cliente, Cliente entra no fluxo de recuperação de proposta por proposta “irregular” onde terá de preencher os novos campos/ enviar os novos documentos
- Resposta DCS AML ganha aos dados que o Cliente indicou no formulário **(cf. Onboarding 2.0):**
- Se DCS AML indicar que o Cliente é “PEP/ RCA”, o campo “Património” deve aparecer para o Cliente preencher 
- Se o Cliente respondeu “Não” na questão “É Beneficiário ou Candidato…”) e a consulta à DCS AML indicar que o Cliente é ARI **(cf. Onboarding 2.0)**:
- A resposta “Não” deve ser automaticamente alterada para “Sim, Beneficiário”
- Fluxo de criação de Cliente e da conta na DCS AML, assim como o fluxo de atualização de dados deverá ser mantido (processo gerido pela equipa de DCS AML)
#### Onboarding BFF Endpoints
##### Update proposal – Professional Data

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | longFormProfessionalData | LongFormProfessionalDataRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### Dados Bancários
O sub-módulo IBAN tem como propósito a obter os dados bancários do utilizador.
Se o utilizador aderiu ao SPIN através do seu banco, o IBAN deverá ser pré-preenchido
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-Módulo** |
| --- | --- |
| Fluxo por omissão OK | PRODUCT_CHARACTERISTICS |

#### Diagrama de Sequência
N/A
#### Notas adicionais
N/A
#### Onboarding BFF Endpoints
##### Update proposal – Bank data

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | longFormBankData | LongFormBankDataRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Detalhes do produto 
### Características do produto
Este sub-módulo tem como objetivo permitir ao Cliente definir o plafond a que está a aderir e a respetiva percentagem de pagamento mensal. 
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo por omissão OK | CARD_PERSONALIZATION |

#### Diagrama de Sequência
N/A
#### Notas adicionais
O montante associado à proposta pode variar ao longo da evolução do Cliente no onboarding**:**
- Sempre que é consultado o Scoring, a Universo recebe como output o limite máximo de crédito ao qual o Cliente é elegível.
#### Onboarding BFF Endpoints
##### Update proposal – Product characteristics

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | productCharacteristics | ProductCharacteristicsRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### Personalização do Cartão
Este sub-módulo tem como função permitir ao cliente escolher o nome a gravar no seu Cartão.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo por omissão OK | LOYALTY_CARD_ASSOCIATION |

#### Diagrama de Sequência
N/A
#### Notas adicionais
N/A
#### Onboarding BFF Endpoints
##### Update proposal – Card data

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | cardPersonalization | cardPersonalizationRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Consentimentos 
### Associação a Cartões de Fidelização
Este sub-módulo permite associar o Cartão Universo a contas de parceiros. Exemplificamos de seguida com a associação à conta Cartão Continente do cliente, para que ele possa usufruir de cashback e descontos atribuídos ao Cartão Continente.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Fidelização de cartão continente**
- Se continentCardNumber = null, avançar para o passo 3
- Se continentCardNumber <> ‘’ && (code = null && nonce = null) invocar API do continente para envio de SMS OTP e avançar para o passo 4
- Se continentCardNumber <> ‘’ && (code <> ‘’ && nonce <> ‘’) invocar API do continente para associação de cartão universo e avançar para o passo 3
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo por omissão OK | CONSENTS |

#### Diagrama de Sequência
N/A
#### Notas adicionais
N/A

#### Onboarding BFF Endpoints
##### Update proposal – Fidelity cards

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | fidelityCardAssociation | FidelityCardAssociationRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


### Consentimentos
O módulo de consentimentos tem como objetivo garantir a recolha dos consentimentos legais e de marketing. 
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Se canal = ‘APP\|WEB\|Outbound’ e Método de captura de dados pessoais <> ‘CMD’ | PROOF_OF_LIFE_{provider} |
| Se canal = ‘APP\|WEB\|Outbound’ e Método de captura de dados pessoais = ‘CMD’ | DIGITAL_SIGNATURE_{provider} |
| Se canal = ‘LOJA’ | DIGITAL_SIGNATURE_{provider} |

#### Diagrama de Sequência
N/A
#### Notas adicionais
- O Consentimento “Autorização de Abertura da Conta de Débito” foi eliminado face ao Onboarding 2.0.
- O modulo dos consentimentos deve acompanhar todas as alterações realizadas no âmbito do Product Backlog Item 87634 Atualização do Módulo de Consentimentos | COSMO e Product Backlog Item 87026 Atualização do Módulo de Consentimentos | App
#### Onboarding BFF Endpoints
##### Update proposal - Consents

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | consents | ConsentsRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Prova de Vida
### Prova de Vida
O módulo de prova de vida tem como objetivo confirmar que o cliente é uma pessoa real e está presente no momento da adesão, garantindo segurança e prevenção de fraude no processo digital.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Obtenção de resultado da prova de vida**
- Se Prova de Vida da Multicert, invocar serviço de backend de obtenção dos documentos comprovativos da prova de vida realizada através do SDK.
- **Verificação de elegibilidade**
- Invocar o serviço da AMA, que no Onboarding 2.0 é invocado no fluxo de Scoring.
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Verificação de elegibilidade OK | DIGITAL_SIGNATURE |
| Verificação de elegibilidade NOK | REFUSE |

#### Diagrama de Sequência
N/A
#### Notas adicionais
**APP/WEB/Outbound**
- Caso o Cliente opte pela CMD como método de captura de dados pessoais, nos fluxos de contratação à distância, é dispensada a Prova de Vida.
**APP/Web (mobile)**
- Se o acesso ao módulo for realizado a partir de um SMS ou da leitura de um QR Code, que tiveram origem no canal WEB (desktop), no final do processamento da prova de vida, deverá ser possível que o utilizador escolha se pretende continuar o processo no canal atual ou continuar no canal WEB (desktop).
**WEB (desktop)**
- Ao entrar no ecrã de prova de vida será apresentado ao utilizador um QR Code ou enviado um SMS que permite ao utilizador realizar a prova de vida na APP ou em WEB (mobile); 
**Outbound**
- Ao ativar o módulo da prova de vida, será enviado para o canal a informação de que a prova de vida está em curso e em simultâneo será enviado um SMS para o cliente, para que possa realizar a prova de vida na APP ou em WEB (mobile).
- A partir deste módulo, o utilizador continuará o processo no canal atual, não existindo a possibilidade de continuar no canal Outbound.
**Verificação de elegibilidade**
- Os processos de verificação de elegibilidade devem ser executados, se possível, em paralelo.
- Após um tempo de execução igual ou superior a 30 segundos, o motor de regras deverá avançar para o passo de cálculo do próximo módulo, continuando o passo de verificação de elegibilidade a correr em background.
#### Onboarding BFF Endpoints
##### Update proposal – Proof of life

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | proofOfLife | ProofOfLifeRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Assinatura Digital
### Assinatura Digital
O módulo Assinatura Digital tem como objetivo formalizar o compromisso do Cliente com o produto selecionado.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Resposta do SDK = “Sucesso” | UPLOAD_ADDITIONAL_DOCUMENTATION |
| Resposta do SDK = “Insucesso” | DIGITAL_SIGNATURE |

#### Diagrama de Sequência
N/A
#### Notas adicionais
**Validação de campos de entrada**
- O canal deverá enviar o resultado da resposta da invocação do SDK do parceiro.
#### Onboarding BFF Endpoints
##### Update proposal – Digital signature

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | digitalSignature | DigitalSignatureRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Upload de Documentação Adicional
### Upload de Documentação Adicional
O módulo Upload de Documentação Adicional permite recolher os comprovativos necessários para validar a identidade, situação financeira e morada do Cliente.
#### Orquestração do fluxo
##### Fluxo
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Atualização de proposta**
- Atualizar a proposta na base de dados Onboarding SQL.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo por omissão OK | DOCUMENT_VALIDATION |

#### Diagrama de Sequência
N/A
#### Notas adicionais
**1.Envio de Comprovativo de Dados para Canais Loja e Outbound**
**Identificação e Morada:**
Via Chave Móvel Digital:

| **Comprovativo de Documento** | **Simplificado (RAML 1,2)** | **Intermédio (RAML 3,4)** | **Completo (RAML 5)** | **Notas** |
| --- | --- | --- | --- | --- |
| Identificação | Obtido previamente | Obtido previamente | Obtido previamente | Dispensam envio de comprovativo |
| Morada | Não Requerido | Obtido previamente | Obtido previamente | Dispensam envio de comprovativo |


Via Recolha de Dados Manual:

| **Comprovativo de Documento** | **Simplificado (RAML 1,2)** | **Intermédio (RAML 3,4)** | **Completo (RAML 5)** | **Notas** |
| --- | --- | --- | --- | --- |
| Identificação | Obrigatório | Obrigatório | Obrigatório |  |
| Morada | Não Requerido | Obrigatório | Obrigatório |  |


Loja via OCR (OCR não disponível no Outbound):

| **Comprovativo de Documento** | **Simplificado (RAML 1,2)** | **Intermédio (RAML 3,4)** | **Completo (RAML 5)** | **Notas** |
| --- | --- | --- | --- | --- |
| Identificação | Obtido previamente | Obtido previamente | Obtido previamente | Dispensam envio de comprovativo |
| Morada | Não Requerido | Obrigatório | Obrigatório |  |


**IBAN e Rendimento:**

| **Comprovativo de Documento** | **Simplificado (RAML 1,2)** | **Intermédio (RAML 3,4)** | **Completo (RAML 5)** | **Notas** |
| --- | --- | --- | --- | --- |
| IBAN | Obrigatório *ou* Proxy Lookup = OK | Obrigatório *ou* Proxy Lookup = OK | Obrigatório *ou* Proxy Lookup = OK |  |
| Rendimento | Não Requerido | Obrigatório | Obrigatório |  |


**2.Envio de Comprovativo de Dados para Canais APP e WEB**
**Identificação e Morada:**
Via Chave Móvel Digital:

| **Comprovativo de Documento** | **Simplificado (RAML 1,2)** | **Intermédio (RAML 3,4)** | **Completo (RAML 5)** | **Notas** |
| --- | --- | --- | --- | --- |
| Identificação | Não Requerido | Obtido previamente | Obtido previamente | Dispensam envio de comprovativo |
| Morada | Não Requerido | Obtido previamente | Obtido previamente | Dispensam envio de comprovativo |


Via OCR:

| **Comprovativo de Documento** | **Simplificado (RAML 1,2)** | **Intermédio (RAML 3,4)** | **Completo (RAML 5)** | **Notas** |
| --- | --- | --- | --- | --- |
| Identificação | Não Requerido | Obtido previamente | Obtido previamente | Dispensam envio de comprovativo |
| Morada | Não Requerido | Obrigatório | Obrigatório |  |


Via Recolha de Dados Manual:

| **Comprovativo de Documento** | **Simplificado (RAML 1,2)** | **Intermédio (RAML 3,4)** | **Completo (RAML 5)** | **Notas** |
| --- | --- | --- | --- | --- |
| Identificação | Não Requerido | Obrigatório | Obrigatório |  |
| Morada | Não Requerido | Obrigatório | Obrigatório |  |


**IBAN e Rendimento:**

| **Comprovativo de Documento** | **Simplificado (RAML 1,2)** | **Intermédio (RAML 3,4)** | **Completo (RAML 5)** | **Notas** |
| --- | --- | --- | --- | --- |
| IBAN | Não Requerido | Obrigatório *ou* Proxy Lookup = OK | Obrigatório *ou* Proxy Lookup = OK |  |
| Rendimento | Não Requerido | Obrigatório | Obrigatório |  |


- Cliente pode ser segmentado para regime simplificado, regime intermédio ou regime completo
- Regime de adesão determina que documentação é que o Cliente tem de enviar

Detalhe:
- Cliente é segmentado para um determinado regime de adesão de acordo com:
- Limite de crédito selecionado 
- Respostas processos de backend (e.g. critérios de elegibilidade (*), scoring, DCS AML, entre outros)
- Ver restantes requisitos para mais detalhe, nomeadamente tabelas:
- “Documentos adicionais: regras gerais”
- “Documentos adicionais por regime de adesão” (Canal = Loja/ Outbound)
- “Documentos adicionais por regime de adesão” (Canal = APP/ WEB)
- “Documentos adicionais (potenciais) por método de autenticação (*)”
(*) Exemplo: propostas submetidas no canal de adesão = APP resultam no alerta A.54 via critério de elegibilidade e, portanto, são sempre “Aprovadas com Alertas”


#### Onboarding BFF Endpoints
##### Update proposal – Documents upload

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | documentsUpload | DocumentsUploadRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Validação Documental
### Validação Documental
O módulo Validação Documental tem como propósito a verificação dos documentos submetidos.
Há 2 níveis de validação documental:
Nível 1: Operador IC (responsável pela pré-validação documental, perfil “CS_OUTBOUND_Operador_Adesão”)
Acompanha o Cliente na etapa “Upload Documentos” e pré-valida em tempo real a documentação do Cliente 
No processo de Onboarding até à fase dos consentimentos, este nível só se aplica às propostas submetidas pelo canal de adesão de Outbound
Proposta só é alocada automaticamente à equipa de nível 2 após a equipa de nível 1 ter validado todos os documentos
Nível 2: Agente validação documental final -> perfil “CS_OAP”
Assim que a pré-validação documental é concluída (nível 1), a proposta é alocada automaticamente à equipa de validação documental
#### Orquestração do fluxo
##### Fluxo
- **Validação documental automática**
- Sistema analisa os documentos submetidos pelo Cliente.
- Caso todos os documentos sejam classificados automaticamente como válidos, a proposta segue para o passo 3.
- Caso contrário passa para o fluxo Correção de irregularidades
- **Validação documental manual**
- Agentes de validação documental (nível 1 e, se aplicável, nível 2) verificam os documentos.
- Caso agentes verificam novas irregularidades, passa para o fluxo Correção de irregularidades
- Caso contrário passa para passo 4
- **Submissão dos documentos para backend**
- Após documentos estarem validados, corre o motor de regras de risco
- ** [Alternativa] O motor de regras não identifica que a proposta tem que ser analisada manualmente**
- Cliente é informado do plafond final e as respetivas condições contratuais
- Cliente Avança para o passo 
- **[Alternativa] O motor de regras identifica que a proposta tem que ser analisada manualmente**
- Proposta passa para a etapa “Análise Individual de Crédito”
- **Decisão final**
- **[Alternativa] Proposta recusada**
- Cliente recebe um SMS
- Cliente não avança no processo
- **[Alternativa] Proposta sucesso/aprovação pendente**
- Cliente passa para a etapa “Análise individual de Crédito” 
- **[Alternativa] Proposta sucesso/aprovação final**
- Cliente informado do plafond final
- Cliente passa para o passo 
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar
##### Próximo passo

| **Regra** | **Módulo** |
| --- | --- |
| Fluxo por omissão OK | ACCOUNT_CREATION |


#### Diagrama de Sequência

![image 9](doc-images/image9.png)

#### Notas adicionais
**Métodos de autenticação/ consultas backend**

**Se mecanismo de captura de dados pessoais utilizado - CMD ou OCR**
- Os dados considerados corretos e finais são os extraídos através do OCR (quando aplicável)/ CMD e devem ser os dados associados à proposta e aparecer no frontend à equipa de validação documental
- O Agente deve conseguir na etapa de validação documental editar os dados recolhidos via OCR/ CMD, à exceção do NIF do Cliente (cf. Onboarding 2.0)

**Se mecanismo de captura de dados pessoais utilizado - OCR**
- O Agente tem de validar cada um dos seguintes documentos 
- Certificado da Multicert mais atual (i.e. que inclui a prova de vida) – Obrigatório
- Fotografias originais tiradas no processo Multicert (frente e verso)
- Após a validação documental, se pelo menos 1 dos documentos “Comprovativo de Identificação” estiver marcado como irregular:
- Cliente tem de enviar fotografias do Documento de Identificação (frente e verso) 
- Cliente não passa pela etapa de Prova de vida novamente (dado que já a concluiu)

**Se mecanismo de captura de dados pessoais utilizado - CMD**
- É necessário anexar à proposta um comprovativo gerado pelo Universo com toda a informação disponibilizada pela CMD 
- Este comprovativo gerado automaticamente pelo Universo não vai ser validado pela equipa de validação, tem de estar disponível apenas para consulta
- Template: 
- Este comprovativo deve ser guardado em Bizdcos de acordo com as regras aplicáveis

**Se consulta à AMA OK**
- É necessário anexar à proposta um comprovativo gerado pelo Universo com toda a informação disponibilizada pela AMA
- Template: 
- Este comprovativo gerado automaticamente pelo Universo não vai ser validado pela equipa de validação, tem de estar disponível apenas para consulta (i.e. não aparecem os botões “Documento válido” e “Documento irregular”)
- Este comprovativo deve ser guardado em Bizdocs de acordo com as regras aplicáveis

**Tabela “Motor de regras Análise Individual de Crédito (automático)”**


| **Condição** | **Ação Atual** | **Detalhe Risco** | **Próximos Passos: ** |
| --- | --- | --- | --- |
| Pedido de novo cartão, última conta aberta Universo há mais de 6M e DSTI > 50% | Envio para validação manual | Campo API: Output_PontuacaoVariavel_DSTI | - |
| Pedido de novo cartão, última conta aberta Universo há menos de 6M | Envio para validação manual | - | Rlicar esta regra para todos os produtos Cartão/ USP (e não só para o "Cartão bkcard"). |


- É necessário anexar à proposta um comprovativo gerado pelo Universo com toda a informação disponibilizada pela AMA
Template: 


#### Onboarding BFF Endpoints
##### Update proposal – Document validation

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | TBD | TBD | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Criação de Conta
### Criação de Conta
O módulo Criação de Conta tem como objetivo a ativação da conta e definição de credenciais (para novos Clientes), que ocorre após comunicação da decisão final.
#### Orquestração do fluxo
##### Fluxo
**Onboarding Orchestrator**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (cf. 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Preparação e emissão do evento de criação de conta**
- O backend agrega todos os dados relevantes da proposta.
- O backend emite um evento para o Kafka com o payload necessário ao processo de criação de conta.
- Após a publicação do evento, atualiza o estado da proposta na base de dados Onboarding SQL e avança para o passo X
- **Processamento assíncrono pelo Service Management**
- O Service Management consome o evento do Kafka e inicia o processo completo de craição de subscrição, incluindo:
- Criação da nova subscrição no Service Management;
- Criação de registo na MPE;
- Criação de registo na Mambu;
- Criação de registo na ODS;
- Ativação do utilizador no Identity;
- Eventuais integrações adicionais dependentes do produto.
- **Comunicação do estado da criação de conta**
- O Service Management envia um evento para o SignalR se o processo for concluído com sucesso dentro de 2 minutos.
- Se o Service Management concluir o processo após o timeout, envia um SMS ao cliente com deeplink para o ecrã de criação de conta digital.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta e a informação sobre o próximo passo a apresentar.
**Frontend**
- **Monitorização do estado da criação de conta**
- O frontend subscreve um tópico de SignalR para acompanhar o estado da criação da conta.
- **Gestão de timeout**
- Caso o evento de sucesso seja recebido dentro do prazo, o frontend direciona o cliente para o passo de definição de password.
- Caso o evento não seja recebido no prazo, o fontend apresenta um ecrã indicando que o cliente receberá um SMS com instruções quando o processo estiver concluído.
##### Próximo passo

| **Regra** | **Módulo** |
| --- | --- |
| Fluxo por omissão OK | LOGIN |

#### Diagrama de Sequência
N/A
#### Notas adicionais
N/A
#### Onboarding BFF Endpoints
##### Update proposal – Account creation

| URL | **/api/v3/proposals/{proposalId}** |
| --- | --- |
| Request method | **PATCH** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | accountCreation | AccountCreationRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


## Módulo – Recuperação de Propostas
### Recuperação de Propostas
O módulo Recuperação de Propostas tem como propósito garantir ao Cliente a continuidade do processo de adesão independentemente de eventuais quebras no fluxo inicial e garantir aos agentes a possibilidade de gerirem propostas iniciadas previamente e que tiveram alguma interrupção.
#### Orquestração do fluxo
##### Fluxo
**Onboarding BFF**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento Regras de Campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Verificação da existência do utilizador**
- Confirmar se o utilizador já existe no Identity, através da combinação de NIF e Nº de telemóvel.
- Se a combinação NIF e Nº de telemóvel não existir, o utilizador é criado e avança para o passo 3.
- Se o NIF existir com outro Nº de telemóvel, é obtido o utilizador com o NIF introduzido e avança para o passo 3.
- **Envio de OTP SMS**
- Proceder ao envio de OTP por SMS, para permitir a verificação do Nº de telemóvel, associado ao utilizador do Identity.
- Se validação de OTP executada com sucesso, avança para o passo 4.
- Se validação de OTP falhar, aplica regras atuais de validação de MFA e termina fluxo.
- Se cliente indicar que não tem acesso ao Nº de Telemóvel, registado no Identity, termina o fluxo e encaminha cliente para o apoio ao cliente.

**Onboarding Orchestrator**
- **Validação dos campos de entrada**
- Verificar se todos os campos obrigatórios estão preenchidos.
- Garantir que o formato dos dados cumpre as regras definidas (consultar documento Regras de Campos 20250520_Onboarding2.5_CamposFormulário_v1.0.xlsx).
- **Verificação da existência de cliente e/ ou subscrições ativas:**
- Validar através de chamada ao Service Management se existe algum cliente ativo, associado ao userId do Identity, bem como se tem alguma subscrição ativa do produto que está a subscrever
- Se cliente ativo e subscrição ativa igual a produto a subscrever, avança para passo 7 (estado recusada).
- Se cliente ativo e produto a subscrever não existe nas subscrições do cliente, avança para o passo 6.
- Se cliente não existe, avança para passo 6.
- **Verificação da existência de uma proposta ativa, associada ao userId:**
- Se existir uma proposta ativa, avançar para o passo 8.
- Se não existir uma proposta ativa, avançar para o passo 7.
- **Criação de proposta**
- Inserir uma nova proposta na base de dados Onboarding SQL, associando o userId do Identity e os dados de entrada validados.
- **Cálculo do próximo passo**
- Determinar qual o próximo passo a apresentar ao utilizador, de acordo com as regras de negócio.
- **Retorno de dados**
- Disponibilizar os dados da proposta criada (ou já existente) e a informação sobre o próximo módulo a apresentar.
##### Próximo passo

| **Regra** | **Sub-módulo** |
| --- | --- |
| Fluxo por omissão OK | N/A |

#### Diagrama de Sequência
N/A
#### Notas adicionais
N/A
#### Onboarding BFF Endpoints
##### Proposal recovery

| URL | **/api/v3/proposals** |
| --- | --- |
| Request method | **POST** |
| Return value type | application/json |
| Request parameters | Parameter name | Data type | Parameter type | Required |
| Canal | X-Channel | string | header | Y |
| Request object | proposalRecovery | ProposalRecoveryRequest | body | Y |
| Return parameters | Parameter name | Data type |
| Return success object | data | DataResponse |


# Anexos
## Onboarding BFF Data Types
### ProposalRecoveryRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| fiscalNumber | string | Y |  |
| phoneNumber | string | Y |  |

### ShortFormStepOneRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| fiscalNumber | string | Y |  |
| phoneNumber | string | Y |  |
| email | string | Y |  |
| promotionalCode | string | N |  |

### ShortFormStepTwoRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| fullName | string | Y |  |
| documentType | string | Y |  |
| dateOfBirth | string | Y |  |
| nationality | string | Y |  |
| contractType | string | Y |  |
| netIncome | double | Y |  |

### PrecontractualInfoRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| fin | boolean | Y |  |
| generalConditions | boolean | Y |  |
| comissions | boolean | Y |  |
| loyaltyConditions | boolean | Y |  |
| terms | boolean | Y |  |

### LongFormCaptureMethodsRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| captureMethod | string | Y |  |

### LongFormCmdRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| personalData | PersonalDataRequest | Y |  |
| fiscalAddress | FiscalAddressRequest | N |  |

### LongFormOcrRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| status | string | Y |  |

### LongFormPersonalDataRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| dataInputMethod | string | Y | CMD; OCR; MANUAL |
| identificationDocument | IdentificationDocumentRequest | Y |  |
| socialSecurityNumber | string | N |  |
| birthDate | date | Y |  |
| maritalStatus | string | N |  |
| dependentNumber | string | Y |  |
| nationality | string | Y |  |
| placeBirth | string | Y |  |
| otherNationality | boolean | Y |  |

### PersonalDataRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| nic | string | Y |  |
| fiscalNumber | string | Y |  |
| niss | string | Y |  |
| fullName | string | Y |  |
| nationality | string | Y |  |
| birthDate | date | Y |  |
| gender | string | N |  |
| docExpiration | date | Y |  |

### FiscalAddressRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| zipCode | string | Y |  |
| city | string | Y |  |
| address | string | Y |  |
| doorNumber | string | N |  |
| housingType | string | Y |  |
| country | string | Y |  |

### IdentificationDocumentRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| idTypeCode | string | Y |  |
| idNumber | string | Y |  |
| idExpiryDate | datetime | Y |  |

### DataResponse

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| proposal | ProposalResponse | Y |  |
| nextModule | NextModuleResponse | Y |  |

### ProposalResponse

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| id | string | Y |  |
| status | string | Y |  |


### NextModuleResponse

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| module | string | Y |  |
| fields | NextModuleFieldResponse[] | N |  |

### NextModuleFieldResponse

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| fieldName | string | Y |  |
| defaultValue | object | N |  |
| previousValue | object | N |  |
| visible | boolean | Y |  |
| readOnly | boolean | Y |  |
| required | boolean | Y |  |

### ServiceProductsResponse

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| items | Item[] | Y |  |
| item.description | string | Y |  |
| item.id | string | Y |  |
| item.key | string | Y |  |
| item.providerId | string | Y |  |
| intem.provider | string | Y |  |
| item.serviceProductTypeId | string | Y |  |
| item.serviceProductType | string | Y |  |
| item.properties | string[] | Y |  |
| item.createdBy | string | Y |  |
| item.createdOn | datetime | Y |  |
| item.isActive | boolean | Y |  |
| item.updatedBy | string | Y |  |
| item.updatedOn | datetime | Y |  |
| pageCount | integer | Y |  |
| pageIndex | integer | Y |  |
| pageSize | integer | Y |  |
| rowCount | integer | Y |  |

### LongFormAdressRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| dataInputMethod | string | Y |  |
| postalCode | string | Y |  |
| municipality | string | Y |  |
| ficalAdress | string | Y |  |
| doorNumberFloor | string | Y |  |
| housingType | string | Y |  |
| ariBenefitiary | string | Y |  |
| ariAtributionMedium | string | Y |  |
| applicationSubmissionDate | date | Y |  |
| assignmentDate | date | Y |  |
| fiscalAdressDifferentFromResidential | boolean | Y |  |
| postalCodeResidency | string | Y |  |
| municipalityResidency | string | Y |  |
| AdressResidency | string | Y |  |
| doorNumberFloorResidency | string | Y |  |
| residencyInAnotherCountry | boolean | Y |  |
| selectCountry | string | Y |  |

### LongFormProfessionalRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| dateSince | data | Y |  |
| endOfContractDate | data | Y |  |
| previousProfessionalArea | string | Y |  |
| profession | string | Y |  |
| activitySector | string | Y |  |
| employerNif | number | N |  |
| employerName | string | N |  |
| employerCaeCode | string | N |  |
| isPoliticalExposed | boolean | Y |  |
| worksAbroad | boolean | Y |  |
| workCountry | String | Y |  |
| educationalQualifications | String | Y |  |
| hasOtherPublicOffice | boolean | Y |  |

### LongFormIbanRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| dataInputMethod | string | Y |  |
| IBAN | string | Y |  |
| accountOpeningYear | string | Y | Preenchido manualmente pelo cliente |

### LongFormBankDataRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| TBD |  | Y |  |

### ProductCharacteristicsRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| requestedCreditLimit | number | Y |  |
| endOfMonthPaymentPercentage | double | Y |  |

### CardPersonalizationRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| nameToEngrave | string | Y |  |

### FidelityCardAssociationRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| fidelizationNumber | number | Y |  |


### ConsentsRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| contractualOptions | boolean | Y |  |
| consentToProcessingPersonalData | boolean | Y |  |
| rightToOpposeMarketing | boolean | Y |  |

### ProofOfLifeRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| TBD |  | Y |  |

### DigitalSignatureRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| TBD |  | Y |  |

### DocumentsUploadRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| TBD |  | Y |  |

### AccountCreationRequest

| Parameter name | Data type | Required | Notes |
| --- | --- | --- | --- |
| fidelizationNumber | string | Y |  |


## Códigos dos módulos

| Nome do módulo | Código do módulo |
| --- | --- |
| Short Form – Step 1 | SHORT_FORM_S1 |
| Short Form - Step 2 | SHORT_FORM_S2 |
| Informação pré-contratual | PRECONTRACT_INFO |
| Long Form - Fases do Processo | LONG_FORM_START |
| Long Form - Métodos de Captura de dados pessoais | LONG_FORM_DATA_COLLECT |
| Long Form - Chave Móvel Digital | LONG_FORM_CMD |
| Long Form - OCR | LONG_FORM_OCR_{} |
| Long Form - Dados Pessoais | LONG_FORM_PERSONAL_DATA |
| Long Form - Morada | LONG_FORM_ADDRESS |
| Long Form - Dados Profissionais | LONG_FORM_PROFESSIONAL_DATA |
| Long Form - Dados Bancários | LONG_FORM_BANK_DATA |
| Detalhes do produto - Características do produto | PRODUCT_CHARACTERISTICS |
| Detalhes do produto - Personalização do Cartão | CARD_PERSONALIZATION |
| Consentimentos - Associação a Cartões de Fidelização | LOYALTY_CARD_ASSOCIATION |
| Consentimentos | CONSENTS |
| Prova de Vida | PROOF_OF_LIFE_{} |
| Assinatura Digital | DIGITAL_SIGNATURE_{} |
| Upload de Documentação Adicional | UPLOAD_ADDITIONAL_DOCUMENTATION |
| Validação Documental | DOCUMENT_VALIDATION |
| Criação de Conta | ACCOUNT_CREATION |
| Não Elegível | REFUSE |


## Propriedades recolhidas pelo Firebase

| Nome do campo | Descrição | Tipo de Recolha | Categoria |
| --- | --- | --- | --- |
| user_id | Identificador único de utilizador (reservado) | Automático | Propriedade de Utilizador |
| first_open_time | Data/hora da primeira abertura da aplicação | Automático | Propriedade de Utilizador |
| first_visit_time | Data/hora da primeira visita/sessão | Automático | Propriedade de Utilizador |
| app_version | Versão da build da aplicação | Automático | Dispositivo/Plataforma |
| device_model | Modelo do dispositivo | Automático | Dispositivo/Plataforma |
| device_brand | Marca/fabricante do dispositivo | Automático | Dispositivo/Plataforma |
| device_category | Tipo de dispositivo (telemóvel, tablet, TV) | Automático | Dispositivo/Plataforma |
| operating_system | Nome e versão do sistema operativo | Automático | Dispositivo/Plataforma |
| language | Idioma/configuração regional do dispositivo | Automático | Dispositivo/Plataforma |
| country | País/região do utilizador | Automático | Dispositivo/Plataforma |
| app_instance_id | ID único atribuído à instalação da aplicação | Automático | Dispositivo/Plataforma |
| firebase_screen_id | ID único do ecrã atual | Automático | Dispositivo/Plataforma |
| firebase_screen_class | Nome da classe ou componente do ecrã atual | Automático | Dispositivo/Plataforma |
| firebase_screen | Nome do ecrã atualmente visualizado | Automático | Dispositivo/Plataforma |
| session_start | Data/hora do início da sessão | Automático | Dispositivo/Plataforma |
| session_count | Número de sessões iniciadas | Automático | Dispositivo/Plataforma |


# Informações adicionais e Contactos
## Informações adicionais
Resumo do trabalho desenvolvido e por desenvolver e de que forma este update representa uma melhoria técnica no Onboarding de clientes Universo.

| **Passo** | **Detalhe** | **Responsável** |
| --- | --- | --- |
| **Criação de conta** | Depende de um segundo passo associado a criação de cartão temporário, no entanto o fluxo de cartões temporários permanece em revisão | **Universo** |
|  |  |  |
|  |  |  |
|  |  |  |


## Contactos
Para quaisquer esclarecimentos relativamente ao presente documento, encontram-se abaixo nomeada(s) a(s) respetiva(s) pessoa(s) de contato.

| **Nome** | **E-mail** |
| --- | --- |
| Andreia Bandarra Henriques | andreia.bandarra.henriques@nttdata.com |
| André João Gonçalves |  |
| Vittor Borges | vgborges@universo.com |

