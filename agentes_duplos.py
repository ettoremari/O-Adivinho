#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Orquestrador de dois agentes para O Adivinho.

Os dois agentes têm filas/categorias próprias, mas compartilham o banco e
uma única instância do Ollama. A inferência é intencionalmente serializada:
evita duas solicitações pesadas simultâneas no Ryzen 5 5600G.
"""
import argparse
import json
import time
from pathlib import Path

import agente_autonomo as core

ROOT = Path(__file__).resolve().parent
DEFAULT_FILE = ROOT / "config_duplo.json"

DEFAULT_CONFIG = {
    "intervalo_entre_ciclos": 45,
    "agentes": [
        {
            "nome": "AGENTE 1 — FAMOSOS E PERSONALIDADES",
            "max_personagens_por_ciclo": 8,
            "categorias": [
                "Atores do Brasil",
                "Cantores do Brasil",
                "Apresentadores de televisão do Brasil",
                "Personalidades da Internet do Brasil",
                "Influenciadores digitais do Brasil",
                "Atores dos Estados Unidos",
                "Cantores dos Estados Unidos",
                "Políticos do Brasil",
                "Presidentes do Brasil",
                "Cientistas do Brasil",
                "Escritores do Brasil"
            ]
        },
        {
            "nome": "AGENTE 2 — ESPORTES E FICÇÃO",
            "max_personagens_por_ciclo": 8,
            "categorias": [
                "Futebolistas do Brasil",
                "Futebolistas de Portugal",
                "Futebolistas da Argentina",
                "Jogadores de futebol da Inglaterra",
                "Personagens de anime e mangá",
                "Personagens de Dragon Ball",
                "Personagens de Naruto",
                "Personagens de One Piece",
                "Personagens da Marvel Comics",
                "Personagens da DC Comics",
                "Personagens de jogos eletrônicos",
                "Figuras da mitologia grega"
            ]
        }
    ]
}


def carregar_config(path):
    if not path.exists():
        path.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
        return DEFAULT_CONFIG
    user = json.loads(path.read_text(encoding="utf-8"))
    merged = {**DEFAULT_CONFIG, **user}
    if not isinstance(merged.get("agentes"), list) or len(merged["agentes"]) != 2:
        raise ValueError("config_duplo.json precisa conter exatamente dois agentes.")
    return merged


def executar_agente(agent, base_config):
    cfg = {**base_config}
    cfg["categorias"] = agent["categorias"]
    cfg["max_personagens_por_ciclo"] = int(agent.get("max_personagens_por_ciclo", 8))
    print("\n" + "=" * 68)
    print(agent["nome"])
    print("Categorias:", len(cfg["categorias"]))
    print("Lote máximo:", cfg["max_personagens_por_ciclo"])
    print("=" * 68)
    # run_cycle já compartilha banco JSON, pendentes e estado e atualiza o HTML.
    # A chamada sequencial impede colisões nos arquivos e no modelo Ollama.
    return core.run_cycle(cfg)


def main():
    parser = argparse.ArgumentParser(description="Executa os dois agentes de O Adivinho.")
    parser.add_argument("--uma-vez", action="store_true", help="Executa um ciclo de cada agente e encerra.")
    parser.add_argument("--config", default=str(DEFAULT_FILE), help="Arquivo de configuração dos dois agentes.")
    args = parser.parse_args()

    config = carregar_config(Path(args.config))
    base_config = core.read_json(core.CONFIG_PATH, core.DEFAULT_CONFIG)
    base_config = {**core.DEFAULT_CONFIG, **base_config}

    print("=" * 68)
    print("O ADIVINHO — DOIS AGENTES AUTÔNOMOS")
    print("Agente 1: famosos e personalidades")
    print("Agente 2: esportes e ficção")
    print("Ollama:", base_config["modelo_ollama"])
    print("Banco compartilhado:", core.DB_PATH)
    print("Execução coordenada: um agente por vez na etapa de IA.")
    print("Para parar: Ctrl+C")
    print("=" * 68)

    while True:
        for agent in config["agentes"]:
            try:
                executar_agente(agent, base_config)
            except KeyboardInterrupt:
                raise
            except Exception as exc:
                print(f"[ERRO] {agent['nome']}: {exc}")
        if args.uma_vez:
            break
        time.sleep(max(5, int(config.get("intervalo_entre_ciclos", 45))))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[ENCERRADO] Agentes parados pelo usuário.")
