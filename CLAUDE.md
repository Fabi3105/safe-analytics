# Regras do projeto

- Nunca abrir, consultar, imprimir ou enviar dados reais, nem o conteúdo de `workspace/`, `.env` ou credenciais.
- Desenvolver e testar somente com dados sintéticos gerados pelos testes.
- Para depurar dados reais, pedir ao usuário apenas a mensagem sem valores. Não usar `--debug` com arquivos reais.
- O produto não pode ter IA, telemetria, CDN nem chamadas externas.
- A saída de terminal do produto mostra apenas contagens, nunca valores.
- Rodar `.venv\Scripts\python.exe -m pytest -q` antes de cada commit.
- Manter o GitHub atualizado e nunca usar `--no-verify`.
- **O repositório é PÚBLICO, por decisão do dono, desde o primeiro commit (21/11/2026).** Esta
  linha dizia "GitHub privado" e isso nunca foi verdade: a regra ficou 23 dias publicada
  contradizendo o repositório que o leitor tem aberto na frente. Tudo o que entra aqui é
  visível para qualquer pessoa no instante do push.
- Em consequência, **nenhum caminho de máquina, nome de máquina ou nome de pasta de trabalho
  entra em arquivo versionado** — nem em texto, nem dentro de imagem, que é por onde isso já
  escapou. Texto tem portão (`scripts/guard_commit.py`); imagem não tem portão nenhum e se
  fecha por conferência declarada em `tests/test_capturas_do_tutorial.py`.
- **Revisão de segurança do repositório público feita em 14/12/2026**, sobre `main` em `5754e46`.
  O relatório dela está guardado nas **notas de plano do projeto, fora do repositório**, e o
  arquivo **começa com** `auditoria-repo-publico-2026-12-14`. Nem o caminho nem o nome completo
  entram aqui, e os dois têm o mesmo motivo: o caminho passa pelo perfil de usuário da máquina
  do dono, e o fim do nome é nome de pasta de trabalho. Escrever qualquer um dos dois cometeria
  dentro desta regra o vazamento que ela proíbe, e o portão bloquearia o commit, com razão.
