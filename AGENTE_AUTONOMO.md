# Agente autônomo local — O Adivinho

Este agente roda no Windows, pesquisa novos nomes em categorias da Wikipédia, reúne fontes da Wikipédia e DuckDuckGo, classifica os 76 atributos existentes usando Ollama e grava os resultados em JSON. Não usa Cloudflare.

## Requisitos

- Windows 10/11
- Python 3.10 ou superior
- Ollama instalado
- Internet para descoberta e pesquisa
- 8 GB de RAM no mínimo; 16 GB ou mais recomendados. Sem GPU dedicada, o modelo roda na CPU e pode ser lento.

## Instalação

1. Instale Python em https://www.python.org/downloads/ (marque **Add Python to PATH**).
2. Instale Ollama em https://ollama.com/download.
3. Abra o Prompt de Comando na pasta do projeto e execute:

   ```bat
   ollama pull qwen2.5:3b
   python -m venv .venv
   .venv\Scripts\activate
   python -m pip install --upgrade pip
   pip install -r requirements_agente.txt
   ```

4. Teste o modelo:

   ```bat
   ollama run qwen2.5:3b
   ```

   Digite uma pergunta; depois saia com `/bye`. O serviço do Ollama deve continuar disponível em `http://localhost:11434`.

## Primeira execução (teste controlado)

Execute um ciclo e encerre:

```bat
python agente_autonomo.py --uma-vez
```

O agente cria a pasta `banco` e os arquivos:

- `banco/personagens.json`: registros aprovados, com atributos e fontes.
- `banco/pendentes.json`: registros que não passaram pelo critério mínimo.
- `banco/estado_agente.json`: cursores de paginação para continuar de onde parou.

## Execução contínua

```bat
python agente_autonomo.py
```

Ele continua pesquisando em ciclos até você pressionar **Ctrl+C**. Também pode abrir `iniciar_agente.bat`.

## Integrar automaticamente ao HTML

O agente mantém o JSON como banco principal. Para também gerar uma cópia HTML atualizada:

1. O `config_agente.json` já vem configurado para o arquivo principal existente no repositório: `o_adivinho (1).html`.
2. O agente gera a cópia `o_adivinho_atualizado.html` na pasta do projeto.
3. Se você renomear ou mover o HTML original, ajuste `html_origem` e `html_saida` no arquivo de configuração.
4. Reinicie o agente.

O arquivo original não é sobrescrito: a saída é uma cópia atualizada. Use essa cópia para testar o jogo.

**Importante:** localize o HTML real do jogo no repositório e configure o caminho correto. O script não escolhe um HTML aleatório.

## Ajustes

- `max_personagens_por_ciclo`: quantidade máxima de candidatos por ciclo.
- `pausa_entre_personagens_segundos`: intervalo entre pesquisas.
- `pausa_entre_ciclos_segundos`: intervalo entre ciclos.
- `categorias`: categorias da Wikipédia exploradas automaticamente.
- `modelo_ollama`: modelo instalado no Ollama.

## Como funciona a qualidade dos dados

- Cada atributo recebe `true`, `false` ou `null`.
- `null` significa que as fontes não permitem concluir; não significa `false`.
- Um registro só é publicado se a IA classificar sua identidade como pessoa real ou personagem fictício e preencher pelo menos o mínimo configurado de atributos conhecidos.
- Os demais ficam em `pendentes.json`.
- As fontes e URLs consultadas são guardadas junto de cada personagem.

Isso reduz erros, mas não garante classificação perfeita: modelos pequenos podem interpretar fontes incorretamente. Confira amostras do JSON antes de substituir a base usada em uma versão pública do jogo.

## Observações

- O computador precisa permanecer ligado e conectado à internet.
- O agente não envia o banco para nuvem. As consultas são feitas à Wikipédia/DuckDuckGo e o modelo Ollama roda localmente.
- Respeite limites e termos dos serviços consultados; não diminua excessivamente as pausas.
- O banco JSON pode crescer bastante; faça cópias de segurança da pasta `banco`.
