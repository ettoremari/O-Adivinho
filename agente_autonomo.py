#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agente autônomo local para expandir o banco de O Adivinho.

Reutiliza os 76 atributos definidos em gerar_atributos_local.py.
Descobre páginas por categorias da Wikipédia, pesquisa fontes e classifica com Ollama.
"""
import argparse
import json
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests
from ddgs import DDGS

from gerar_atributos_local import ALL_KEYS, PERGUNTAS, mesclar_no_html

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config_agente.json"
DB_PATH = ROOT / "banco" / "personagens.json"
STATE_PATH = ROOT / "banco" / "estado_agente.json"
PENDENTES_PATH = ROOT / "banco" / "pendentes.json"
OLLAMA_URL = "http://localhost:11434/api/generate"
HEADERS = {"User-Agent": "O-Adivinho-AutonomousAgent/1.0 (local educational project)"}

DEFAULT_CONFIG = {
    "idioma_wikipedia": "pt",
    "modelo_ollama": "qwen2.5:3b",
    "pausa_entre_personagens_segundos": 3,
    "pausa_entre_ciclos_segundos": 30,
    "max_personagens_por_ciclo": 20,
    "resultados_busca": 5,
    "limite_minimo_atributos_conhecidos": 12,
    "categorias": [
        "Cientistas do Brasil", "Cientistas dos Estados Unidos",
        "Futebolistas do Brasil", "Futebolistas de Portugal",
        "Atores do Brasil", "Atores dos Estados Unidos",
        "Cantores do Brasil", "Cantores dos Estados Unidos",
        "Escritores do Brasil", "Escritores dos Estados Unidos",
        "Políticos do Brasil", "Presidentes do Brasil",
        "Personagens de anime e mangá", "Personagens da Marvel Comics",
        "Personagens da DC Comics", "Personagens de Dragon Ball",
        "Personagens de Naruto", "Personagens de One Piece",
        "Personagens de jogos eletrônicos", "Figuras da mitologia grega"
    ],
    "html_origem": "",
    "html_saida": "o_adivinho_atualizado.html"
}


def read_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def normalize_name(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", value)


def discover_category(category, language, cursor):
    prefix = "Categoria" if language == "pt" else "Category"
    url = f"https://{language}.wikipedia.org/w/api.php"
    params = {
        "action": "query", "list": "categorymembers",
        "cmtitle": f"{prefix}:{category}", "cmtype": "page",
        "cmlimit": 50, "format": "json"
    }
    if cursor:
        params["cmcontinue"] = cursor
    response = requests.get(url, params=params, headers=HEADERS, timeout=30)
    response.raise_for_status()
    data = response.json()
    names = []
    for page in data.get("query", {}).get("categorymembers", []):
        title = page.get("title", "").strip()
        if not title or ":" in title or title.lower().startswith(("lista de", "lista ")):
            continue
        names.append(title)
    next_cursor = data.get("continue", {}).get("cmcontinue")
    return names, next_cursor


def research_person(name, language, max_results):
    """Coleta resumo da Wikipédia e resultados de busca com URLs."""
    sources = []
    wiki_url = f"https://{language}.wikipedia.org/w/api.php"
    try:
        params = {
            "action": "query", "prop": "extracts|info", "exintro": 1,
            "explaintext": 1, "inprop": "url", "titles": name,
            "format": "json", "redirects": 1
        }
        data = requests.get(wiki_url, params=params, headers=HEADERS, timeout=25).json()
        pages = data.get("query", {}).get("pages", {})
        for page in pages.values():
            extract = page.get("extract", "").strip()
            if extract:
                sources.append({
                    "tipo": "wikipedia", "titulo": page.get("title", name),
                    "url": page.get("fullurl", ""),
                    "trecho": extract[:5000]
                })
    except Exception as exc:
        print(f"  [aviso] Wikipédia: {exc}")

    try:
        with DDGS() as search:
            for item in search.text(f'"{name}" biografia', max_results=max_results, region="br-pt"):
                if item.get("body"):
                    sources.append({
                        "tipo": "busca", "titulo": item.get("title", ""),
                        "url": item.get("href", ""),
                        "trecho": item.get("body", "")[:1200]
                    })
    except Exception as exc:
        print(f"  [aviso] busca web: {exc}")
    return sources


def classify_with_ollama(name, sources, model):
    questions = "\n".join(f'- "{key}": {question}' for key, question in PERGUNTAS.items())
    evidence = "\n\n".join(
        f"FONTE: {s['titulo']} | URL: {s['url']}\n{s['trecho']}"
        for s in sources
    )
    prompt = f"""Você classifica personagens para o jogo O Adivinho.
Personagem: {name}

FONTES COLETADAS (podem conter erros; não invente fatos):
{evidence[:14000] or "Nenhuma fonte encontrada."}

Retorne somente um JSON com a chave "atributos", contendo EXATAMENTE as chaves abaixo.
Cada valor deve ser true, false ou null.
Use null quando as fontes não permitirem concluir. Não transforme ausência de informação em false.
Para perguntas subjetivas ou ambíguas, use null. Não use conhecimento presumido como se fosse evidência.

ATRIBUTOS:
{questions}

Regras adicionais:
- "real" e "personagem_ficticio" devem ser coerentes.
- "vivo" deve refletir a situação atual quando for pessoa real.
- Não atribua nacionalidade apenas pela língua ou local de nascimento sem evidência suficiente.
- Responda JSON puro, sem markdown.
"""
    response = requests.post(
        OLLAMA_URL,
        json={"model": model, "prompt": prompt, "stream": False,
              "format": "json", "options": {"temperature": 0}},
        timeout=300
    )
    response.raise_for_status()
    raw = response.json().get("response", "")
    result = json.loads(raw)
    attrs = result.get("atributos", result)
    normalized = {}
    for key in ALL_KEYS:
        value = attrs.get(key)
        normalized[key] = value if value is True or value is False else None
    return normalized


def validate_record(attrs, min_known):
    known = sum(value is not None for value in attrs.values())
    identity_ok = attrs.get("real") is True or attrs.get("personagem_ficticio") is True
    return identity_ok and known >= min_known, known


def integrate_html(config, database):
    source = config.get("html_origem", "").strip()
    if not source:
        return
    source_path = Path(source)
    if not source_path.is_absolute():
        source_path = ROOT / source_path
    if not source_path.exists():
        print(f"[aviso] HTML de origem não encontrado: {source_path}")
        return
    output = Path(config.get("html_saida", "o_adivinho_atualizado.html"))
    if not output.is_absolute():
        output = ROOT / output
    mapping = {
        name: record["atributos"]
        for name, record in database.get("personagens", {}).items()
        if record.get("status") == "aprovado"
    }
    mesclar_no_html(source_path, mapping, output)


def run_cycle(config, once=False):
    database = read_json(DB_PATH, {"versao": 1, "personagens": {}})
    state = read_json(STATE_PATH, {"cursores": {}, "categorias_esgotadas": []})
    pending = read_json(PENDENTES_PATH, {"personagens": {}})
    known_names = {normalize_name(n) for n in database["personagens"]}
    known_names.update(normalize_name(n) for n in pending["personagens"])
    candidates = []

    categories = config["categorias"]
    exhausted = set(state.get("categorias_esgotadas", []))
    for category in categories:
        if category in exhausted:
            continue
        cursor = state.get("cursores", {}).get(category)
        print(f"\n[descoberta] Categoria: {category}")
        try:
            names, next_cursor = discover_category(category, config["idioma_wikipedia"], cursor)
        except Exception as exc:
            print(f"  [aviso] não foi possível consultar categoria: {exc}")
            continue
        state.setdefault("cursores", {})[category] = next_cursor
        if not next_cursor:
            exhausted.add(category)
        for name in names:
            key = normalize_name(name)
            if key not in known_names:
                known_names.add(key)
                candidates.append((name, category))
        if len(candidates) >= config["max_personagens_por_ciclo"]:
            break

    state["categorias_esgotadas"] = sorted(exhausted)
    if len(exhausted) == len(categories):
        print("[descoberta] Todas as categorias chegaram ao fim; reiniciando a paginação para futuras atualizações.")
        state["categorias_esgotadas"] = []
        state["cursores"] = {}
    write_json(STATE_PATH, state)

    if not candidates:
        print("[ciclo] Nenhum nome novo encontrado neste ciclo.")
        return 0

    processed = 0
    for index, (name, category) in enumerate(candidates[:config["max_personagens_por_ciclo"]], 1):
        print(f"\n[{index}/{min(len(candidates), config['max_personagens_por_ciclo'])}] Pesquisando: {name}")
        sources = research_person(name, config["idioma_wikipedia"], config["resultados_busca"])
        try:
            attrs = classify_with_ollama(name, sources, config["modelo_ollama"])
            approved, known = validate_record(attrs, config["limite_minimo_atributos_conhecidos"])
            record = {
                "nome": name, "categoria_descoberta": category,
                "atributos": attrs, "fontes": sources,
                "atributos_conhecidos": known,
                "status": "aprovado" if approved else "pendente",
                "atualizado_em": datetime.now(timezone.utc).isoformat()
            }
            target = database["personagens"] if approved else pending["personagens"]
            target[name] = record
            write_json(DB_PATH, database)
            write_json(PENDENTES_PATH, pending)
            print(f"  {'[APROVADO]' if approved else '[PENDENTE]'} {known}/{len(ALL_KEYS)} atributos conhecidos")
            processed += 1
            if approved:
                integrate_html(config, database)
        except Exception as exc:
            print(f"  [erro] {name}: {exc}", file=sys.stderr)
        time.sleep(config["pausa_entre_personagens_segundos"])

    print(f"\n[CICLO CONCLUÍDO] {processed} personagem(ns) processado(s); {len(database['personagens'])} aprovado(s) no banco.")
    return processed


def main():
    parser = argparse.ArgumentParser(description="Agente autônomo local do O Adivinho")
    parser.add_argument("--uma-vez", action="store_true", help="Executa apenas um ciclo e encerra")
    parser.add_argument("--config", default=str(CONFIG_PATH), help="Caminho do arquivo de configuração")
    args = parser.parse_args()

    config_path = Path(args.config)
    config = read_json(config_path, DEFAULT_CONFIG)
    if not config_path.exists():
        write_json(config_path, DEFAULT_CONFIG)
        config = DEFAULT_CONFIG.copy()
    config = {**DEFAULT_CONFIG, **config}

    print("=" * 62)
    print("O ADIVINHO — AGENTE AUTÔNOMO LOCAL")
    print(f"Modelo: {config['modelo_ollama']} | Categorias: {len(config['categorias'])}")
    print(f"Banco: {DB_PATH}")
    print("Para parar: Ctrl+C")
    print("=" * 62)

    while True:
        run_cycle(config, once=args.uma_vez)
        if args.uma_vez:
            break
        time.sleep(config["pausa_entre_ciclos_segundos"])


if __name__ == "__main__":
    main()
