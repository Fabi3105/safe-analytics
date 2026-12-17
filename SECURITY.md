# Segurança e sigilo

## Controles implementados

- **Motor isolado:** cada análise só lê a fonte escolhida. Rede, outros arquivos, extensões e mudança dessas regras ficam bloqueados.
- **Somente leitura:** consultas passam por um validador. PostgreSQL, MySQL, MariaDB, Oracle, SQLite e DuckDB também recebem sessão de leitura no próprio banco.
- **Função de serviço gerenciado:** o validador recusa, pelo nome qualificado (`esquema.função`), as funções que as extensões de RDS, Aurora, Azure Database, Cloud SQL, AlloyDB e Oracle Autonomous mandam dado para fora do banco — Lambda, S3, Blob Storage e serviços de IA —, as funções que controlam o próprio servidor e o nome de tabela de quatro partes, que lê de outro servidor. A lista fica em `FUNCOES_GERENCIADAS`, em `src/safe_analytics/sqlguard.py`, com a fonte de cada entrada. **Ela é por nome, logo finita**, e função definida pelo cliente pode ter qualquer nome: a testemunha que não depende da lista é o SQL executado, que o dossiê sempre traz. **Com uma exceção, que tem nome:** função de agendamento (`cron.schedule`, do `pg_cron`) executa outro SQL **depois**, fora da consulta e fora do dossiê — é a única classe que derruba também a testemunha de última instância, está barrada por nome, e um agendador novo passaria sem que o dossiê cobrisse a falha. Veja [README.md](README.md#consulta-própria-num-banco-gerenciado-a-proteção-é-por-lista-e-a-lista-é-finita).
- **Cofre:** análises, resultados e identidade visual ficam cifrados com AES-256-GCM e chave derivada da senha por scrypt.
- **Credenciais:** senhas de banco ficam só na memória e somem ao encerrar.
- **Aplicação local:** o servidor aceita apenas `127.0.0.1`, com link de uso único, cookie restrito, verificação de origem e bloqueio de conteúdo externo.
- **Sem valores em logs:** terminal, auditoria e erros mostram contagens, hashes e categorias.
- **Auditoria:** cada execução, relatório e exportação registra hash, contagens e versão.
- **Git:** o hook de pre-commit bloqueia formatos de dados, pastas de dados, arquivos acima de 1 MB e credenciais conhecidas.
- **Sem IA:** o produto não contém chamadas a modelos nem telemetria. O campo de perguntas é interpretado por regras locais.
- **Prova de sigilo nos testes:** `tests/test_sigilo.py` roda análise, relatórios, dossiê, exportações e cruzamento com a rede bloqueada e reprova qualquer tentativa de conexão. A interface e o painel exportado são conferidos para não carregar nada de fora, e a suíte de tela reprova qualquer pedido que não vá para `127.0.0.1`.
- **Base cruzada guardada:** o cruzamento por campo comum fica cifrado no cofre, como os demais resultados. O parquet é montado e lido só na memória, nunca aberto no disco, e é apagado junto com a análise. A prévia guardada tem só contagens e nomes já normalizados de lugares sem tradução.
- **Grupos pequenos:** a opção por análise oculta, nas entregas, os números de grupos abaixo do mínimo escolhido. O tamanho do grupo é calculado na própria consulta, sem mudar o resultado nem o hash do dossiê.
- **Integridade do pacote:** antes de rodar qualquer código, o `SafeAnalytics.exe` confere o hash SHA-256 do programa e do Python e, nas bibliotecas, o tamanho de cada arquivo e que nenhum foi acrescentado (forma comum de injetar código em Python). O hash do manifesto fica gravado no próprio `.exe`. `Verificar integridade.bat` confere o hash de todos os arquivos, e o hash do `.exe` de cada versão fica em `INTEGRIDADE.txt` e em `HASHES.md`.
- **Cofre que fecha sozinho:** depois de 5 a 120 minutos sem uso da tela (padrão 30), a chave do cofre, as senhas de banco e a base aberta saem da memória. O botão **Bloquear** faz o mesmo na hora.
- **Senhas erradas:** depois de 5 tentativas, cada nova tentativa espera de 15 segundos a 5 minutos, e a espera vai para a auditoria.
- **Perguntas aos dados:** colunas protegidas não podem ser usadas. Respostas ficam no cofre, a trilha guarda só tipo e hash, e a base aberta sai da memória após 10 minutos sem uso.

## Limites conhecidos

- **Arquivos exportados não são cifrados.** Relatórios, base higienizada e dicionário ficam legíveis em `exportados/`. Use um drive criptografado (BitLocker To Go, por exemplo).
- **O computador hospedeiro pode guardar rastros do sistema**, como registro de execução de programas, lista de dispositivos USB e arquivos de paginação. O programa não grava dados no perfil do usuário, mas não apaga esses registros do Windows.
- **Software de segurança da empresa** pode bloquear a execução pelo drive ou monitorar a máquina.
- **Bancos sem sessão de leitura:** em SQL Server, Firebird e ODBC a proteção principal é o validador. Use sempre um usuário com permissão apenas de leitura.
- **Bancos são copiados para o motor durante a análise**, em temporários cifrados. Bases muito grandes devem usar uma consulta com filtro.
- **Janela de pastas:** o botão Procurar pasta abre a janela nativa do Windows pelo próprio servidor local (API COM do sistema, via ctypes). Só funciona com a sessão aberta, só uma janela por vez, e devolve apenas o caminho escolhido. Nada é instalado e nada sai do computador.
- **Temporários do motor:** quando uma consulta passa do limite de memória, o motor grava temporários na pasta temporária do sistema e os apaga ao fechar. Eles são cifrados com a biblioteca mbedtls embutida no DuckDB, que o próprio DuckDB classifica como não recomendada, por ser menos robusta que a da extensão httpfs. A extensão não é usada porque exigiria download. Sem essa cifra, as consultas grandes falhavam.
- **Cruzamento:** as chaves originais são comparadas no motor isolado antes da proteção. As tabelas de origem são descartadas do motor assim que a base cruzada é criada.
- **O `SafeAnalytics.exe` não tem assinatura digital.** O Windows ou o antivírus da empresa podem alertar ou bloquear a execução.
- **O dossiê de auditoria apoia o auditor, mas não é uma opinião de auditoria** e não atesta conformidade a normas. A amostra de teste exibe identificadores e valores de registros, então o dossiê deve ser tratado como confidencial.
- **Mascaramento reduz o risco, mas não garante anonimização.** Combinações de colunas ainda podem identificar pessoas, e a detecção automática pode falhar. Revise a lista antes de executar.
- **Proteção de grupos pequenos não vale para a base exportada nem para o pacote Power BI**, que levam a base linha a linha. Para esses, use máscara, pseudônimo ou remoção das colunas pessoais.
- **Hash das fontes reaproveitado por 30 minutos:** na mesma sessão, um arquivo com o mesmo tamanho e a mesma data de alteração não é lido de novo para calcular o hash. Uma alteração que preserve tamanho e data exatos só é percebida depois desse prazo.
- **Integridade sem assinatura digital:** a conferência detecta cópia corrompida e alteração do programa ou das bibliotecas, mas quem trocar também o `.exe` passa por ela. Confira o hash do `.exe` com o registrado em `HASHES.md`. Nas bibliotecas, a abertura confere só tamanho e lista; uma troca do mesmo tamanho aparece em `Verificar integridade.bat`. O atalho alternativo `.bat` não faz a conferência.
- **Atualização automática com o cofre fechado:** enquanto o cofre está fechado, as análises não são atualizadas, porque não há chave para ler nem gravar.
- **CSV exportado** preserva os valores. Um texto iniciado por `=` pode ser interpretado como fórmula se aberto em planilha.
- **A auditoria** detecta alterações pontuais, mas quem controla o drive pode reescrever a cadeia inteira. Para prova contra terceiros, guarde o hash final fora do drive.
- **O hook de Git** é local e pode ser ignorado com `--no-verify`.

## Regra para desenvolvimento com IA

Assistentes de IA usados neste repositório nunca devem abrir dados reais, resultados, relatórios, bases exportadas, auditorias de clientes ou credenciais. Desenvolvimento e testes usam somente dados sintéticos.
