# Segurança e sigilo

## Controles implementados

- **Motor isolado:** cada análise só lê a fonte escolhida. Rede, outros arquivos, extensões e mudança dessas regras ficam bloqueados.
- **Somente leitura:** consultas passam por um validador. PostgreSQL, MySQL, MariaDB, Oracle, SQLite e DuckDB também recebem sessão de leitura no próprio banco.
- **Cofre:** análises, resultados e identidade visual ficam cifrados com AES-256-GCM e chave derivada da senha por scrypt.
- **Credenciais:** senhas de banco ficam só na memória e somem ao encerrar.
- **Aplicação local:** o servidor aceita apenas `127.0.0.1`, com link de uso único, cookie restrito, verificação de origem e bloqueio de conteúdo externo.
- **Sem valores em logs:** terminal, auditoria e erros mostram contagens, hashes e categorias.
- **Auditoria:** cada execução, relatório e exportação registra hash, contagens e versão.
- **Git:** o hook de pre-commit bloqueia formatos de dados, pastas de dados, arquivos acima de 1 MB e credenciais conhecidas.
- **Sem IA:** o produto não contém chamadas a modelos nem telemetria. O campo de perguntas é interpretado por regras locais.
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
- **CSV exportado** preserva os valores. Um texto iniciado por `=` pode ser interpretado como fórmula se aberto em planilha.
- **A auditoria** detecta alterações pontuais, mas quem controla o drive pode reescrever a cadeia inteira. Para prova contra terceiros, guarde o hash final fora do drive.
- **O hook de Git** é local e pode ser ignorado com `--no-verify`.

## Regra para desenvolvimento com IA

Assistentes de IA usados neste repositório nunca devem abrir dados reais, resultados, relatórios, bases exportadas, auditorias de clientes ou credenciais. Desenvolvimento e testes usam somente dados sintéticos.
