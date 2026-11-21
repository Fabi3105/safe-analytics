# Segurança e sigilo

## Controles implementados

- **Motor isolado:** cada análise só pode ler o arquivo escolhido. Rede, outros arquivos, instalação de extensões e mudança dessas regras ficam bloqueados.
- **Terminal sem valores:** a linha de comando mostra apenas contagens, e erros do motor são resumidos porque podem citar conteúdo de células. A opção `--debug` desativa essa proteção e só deve ser usada em ambiente seguro.
- **Auditoria:** cada execução registra hash do arquivo, contagens e versão, sem valores dos dados.
- **Git:** o hook de pre-commit bloqueia formatos de dados, pastas de dados, arquivos acima de 1 MB e credenciais conhecidas.
- **Sem IA:** o produto não contém chamadas a modelos nem telemetria.

## Limites conhecidos

- Os resultados em `workspace/` contêm valores reais e **ainda não são criptografados**. Use disco criptografado (BitLocker, por exemplo).
- Na pasta temporária, o motor pode gravar dados durante análises grandes. Ela é apagada ao final, mas uma queda do programa pode deixá-la no disco.
- A auditoria detecta alterações pontuais, mas quem controla a máquina pode reescrever a cadeia inteira. Para prova contra terceiros, o hash final precisa ser guardado fora da máquina ou assinado.
- O hook de Git é local e pode ser ignorado com `--no-verify`.
- O perfil pode expor valores nos campos de mais frequentes, mínimo e máximo. Trate o arquivo como sigiloso.

## Regra para desenvolvimento com IA

Assistentes de IA usados neste repositório nunca devem abrir dados reais, perfis, relatórios, auditorias de clientes ou credenciais. Desenvolvimento e testes usam somente dados sintéticos.
