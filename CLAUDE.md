# Regras do projeto

- Nunca abrir, consultar, imprimir ou enviar dados reais, nem o conteúdo de `workspace/`, `.env` ou credenciais.
- Desenvolver e testar somente com dados sintéticos gerados pelos testes.
- Para depurar dados reais, pedir ao usuário apenas a mensagem sem valores. Não usar `--debug` com arquivos reais.
- O produto não pode ter IA, telemetria, CDN nem chamadas externas.
- A saída de terminal do produto mostra apenas contagens, nunca valores.
- Rodar `.venv\Scripts\python.exe -m pytest -q` antes de cada commit.
- Manter o GitHub privado atualizado e nunca usar `--no-verify`.
