"""Serviço de Inteligência Artificial Generativa com Google Gemini.

Suporta:
- Orquestração assíncrona concorrente e streaming de Server-Sent Events (SSE)
- Síntese sensível ao clima real (temperatura, precipitação e vento)
- Roteiros multi-dias personalizados (1 a 5 dias divididos em turnos)
- Perfis de viajante (Cultural, Gastronômico, Ecoturismo, Família, Econômico)
- Fallback determinístico rico para execução offline ou sem chave de API
"""

import asyncio
import logging
from collections.abc import AsyncGenerator
from typing import Any

from app.core.config import GEMINI_KEY
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

# Catálogo Curado de Perfis de Viajante
ESTILOS_VIAGEM: dict[str, dict[str, str]] = {
    "cultural": {
        "label": "Cultural & Histórico",
        "foco": "Patrimônio arquitetônico, centros históricos, museus e manifestações artísticas locais.",
        "icone": "🏛️",
    },
    "gastronomico": {
        "label": "Gastronômico & Boêmio",
        "foco": "Culinária típica regional, botecos autênticos, feiras gastronômicas e restaurantes tradicionais.",
        "icone": "🍲",
    },
    "ecoturismo": {
        "label": "Ecoturismo & Aventura",
        "foco": "Trilhas ecológicas, cachoeiras, mirantes naturais, praias e contato imersivo com a natureza.",
        "icone": "🌿",
    },
    "familia": {
        "label": "Família & Conforto",
        "foco": "Passeios tranquilos, acessibilidade para todas as idades, segurança e lazer com ritmo leve.",
        "icone": "👨‍👩‍👧‍👦",
    },
    "economico": {
        "label": "Econômico & Mochileiro",
        "foco": "Atrações gratuitas ou de baixo custo, transporte público e refeições com excelente custo-benefício.",
        "icone": "🎒",
    },
}

MODELOS_GEMINI_PREFERENCIAIS = [
    "gemini-flash-lite-latest",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-flash-latest",
]


def _obter_dados_perfis(estilo_viagem: str) -> tuple[str, str]:
    """Extrai rótulos e focos combinados para um ou mais perfis de viajante."""
    chaves = [
        e.strip().lower()
        for e in str(estilo_viagem).split(",")
        if e.strip().lower() in ESTILOS_VIAGEM
    ]
    if not chaves:
        chaves = ["cultural"]
    perfis = [ESTILOS_VIAGEM[k] for k in chaves]
    label_combinado = " + ".join(p["label"] for p in perfis)
    foco_combinado = " | ".join(f"{p['label']}: {p['foco']}" for p in perfis)
    return label_combinado, foco_combinado


def montar_prompt_guia(
    destino: str,
    dias_estadia: int = 1,
    estilo_viagem: str = "cultural",
    clima_info: dict[str, Any] | None = None,
    atrativos: list[str] | None = None,
    gastronomia: list[str] | None = None,
) -> str:
    """Constrói o prompt estruturado incorporando clima real, dias e estilos de viagem."""
    nome_alvo = destino.strip() if destino and destino.strip() else "Brasil"
    dias = max(1, min(5, dias_estadia))
    label_perfil, foco_perfil = _obter_dados_perfis(estilo_viagem)

    # Extrai telemetria climática
    clima = clima_info or {}
    temperatura = clima.get("temperatura", "Agradável")
    condicao = clima.get("condicao", "Tempo estável")
    sensacao = clima.get("sensacao", temperatura)
    vento = clima.get("vento", "Brisa leve")

    atrativos_txt = (
        ", ".join(atrativos[:6])
        if atrativos
        else "Principais marcos históricos e naturais da cidade"
    )
    gastronomia_txt = (
        ", ".join(gastronomia[:5])
        if gastronomia
        else "Pratos típicos regionais e culinária popular"
    )

    if dias == 1:
        secao_dias = (
            "Roteiro Sugerido (1 Dia)\n"
            "Manhã: [1 frase curta e direta com atividade ou atrativo matutino - máx 15 palavras]\n"
            "Tarde: [1 frase curta e direta com atrativo ou passeio da tarde - máx 15 palavras]\n"
            "Noite: [1 frase curta e direta com jantar ou experiência cultural noturna - máx 15 palavras]"
        )
    else:
        linhas_dias = []
        for i in range(1, dias + 1):
            linhas_dias.append(
                f"Dia {i} - [Tema curto]\n"
                f"Manhã: [1 frase direta de atividade matutina - máx 15 palavras]\n"
                f"Tarde: [1 frase direta de atividade vespertina - máx 15 palavras]\n"
                f"Noite: [1 frase direta com jantar ou atividade noturna - máx 15 palavras]"
            )
        secao_dias = f"Cronograma Sugerido ({dias} Dias):\n\n" + "\n\n".join(linhas_dias)

    return (
        f"Você é um assistente de viagens prático, ágil e ultra-objetivo. Seu objetivo é gerar um guia de bordo minimalista, claro e direto ao ponto, otimizado para leitura rápida no celular (leitura em menos de 30 segundos).\n"
        f"Gere um guia conciso para o destino '{nome_alvo}'.\n\n"
        f"--- CONTEXTO E PARÂMETROS DO VIAJANTE ---\n"
        f"• Duração da Viagem: {dias} dia(s)\n"
        f"• Perfil do Viajante: {label_perfil} ({foco_perfil})\n"
        f"• Clima Atual no Destino: {temperatura} ({condicao}), Sensação térmica: {sensacao}, Ventos: {vento}\n"
        f"• Pontos Turísticos Catalogados: {atrativos_txt}\n"
        f"• Referências Gastronômicas: {gastronomia_txt}\n\n"
        f"--- REGRAS DE CONCISÃO ABSOLUTA E ESTILO (MANDATÓRIO) ---\n"
        f"1. SIMPLICIDADE E OBJETIVIDADE: Seja telegráfico, direto e funcional. Cada turno e cada seção deve conter estritamente 1 frase curta (teto de 15 a 20 palavras por item). PROIBIDO produzir parágrafos longos, introduções narrativas ('A jornada começa...', 'pulsa no coração...'), adjetivos floreados ou digressões poéticas.\n"
        f"2. SEM EMOJIS: Não utilize emojis em nenhuma parte do texto (títulos, turnos ou parágrafos).\n"
        f"3. INTEGRAÇÃO CLIMÁTICA PRÁTICA: Em 'Orientações Práticas e Clima', cite a temperatura ({temperatura}) e a condicao ({condicao}) de forma prática em 1 frase curta.\n"
        f"4. SINTONIA COM O PERFIL '{label_perfil}': Selecione apenas as atividades essenciais alinhadas a esse perfil.\n"
        f"5. VERACIDADE FACTUAL E SALVAGUARDA ANTI-ALUCINAÇÃO (MANDATÓRIO):\n"
        f"   - Jamais invente nomes de restaurantes, quiosques, bares, pousadas ou atrações comerciais inexistentes.\n"
        f"   - Recomende apenas estabelecimentos e atrações reais consolidadas do município '{nome_alvo}'.\n"
        f"   - Caso não tenha certeza factual absoluta sobre estabelecimentos comerciais específicos no destino, apresente os pratos típicos e indique onde saborear de forma genérica (ex: nos mercados municipais, nos restaurantes tradicionais do centro histórico, nos quiosques da orla), NUNCA crie marcas ou nomes fictícios.\n"
        f"   - Não atribua atrações de cidades vizinhas ou de outros estados ao destino '{nome_alvo}'.\n\n"
        f"ESTRUTURA OBRIGATÓRIA (siga estritamente os títulos e limites de tamanho):\n\n"
        f"Identidade e Atmosfera Local\n"
        f"[Apenas 1 frase curta de até 20 palavras resumindo a essência de {nome_alvo}]\n\n"
        f"{secao_dias}\n\n"
        f"Tradições Gastronômicas\n"
        f"[Apenas 1 frase curta de até 20 palavras citando 2 a 3 sabores típicos e onde encontrá-los]\n\n"
        f"Orientações Práticas e Clima\n"
        f"[Apenas 1 frase curta de até 20 palavras com dica prática de horário/vestuário para o clima atual]"
    )


async def _executar_gemini_async(prompt: str) -> str | None:
    """Executa a chamada assíncrona nativa com timeout defensivo e Google Search Grounding via client.aio."""
    if not GEMINI_KEY:
        return None
    try:
        client_ai = genai.Client(api_key=GEMINI_KEY)
        for modelo in MODELOS_GEMINI_PREFERENCIAIS:
            try:
                # 1. Tenta com Google Search Grounding e baixa temperatura para eliminar alucinações
                try:
                    config_grounding = types.GenerateContentConfig(
                        temperature=0.2,
                        max_output_tokens=600,
                        tools=[types.Tool(google_search=types.GoogleSearch())],
                    )
                    res = await asyncio.wait_for(
                        client_ai.aio.models.generate_content(
                            model=modelo,
                            contents=prompt,
                            config=config_grounding,
                        ),
                        timeout=9.0,
                    )
                except Exception as exc_grounding:
                    logger.debug(
                        "Grounding com Google Search indisponível no modelo %s: %s. Tentando chamada direta com temperatura 0.2.",
                        modelo,
                        exc_grounding,
                    )
                    config_direto = types.GenerateContentConfig(
                        temperature=0.2,
                        max_output_tokens=600,
                    )
                    res = await asyncio.wait_for(
                        client_ai.aio.models.generate_content(
                            model=modelo,
                            contents=prompt,
                            config=config_direto,
                        ),
                        timeout=7.5,
                    )
                if res and res.text:
                    return str(res.text).strip()
            except Exception as exc_mod:
                logger.debug("Modelo Gemini %s indisponível: %s", modelo, exc_mod)
                continue
    except Exception as exc:
        logger.warning("Falha na chamada Gemini assíncrona nativa: %s", exc)
    return None


async def gerar_guia_ia_async(
    destino: str,
    dias_estadia: int = 1,
    estilo_viagem: str = "cultural",
    clima_info: dict[str, Any] | None = None,
    atrativos: list[str] | None = None,
    gastronomia: list[str] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Gera a síntese completa adaptada a clima, dias e perfil via corrotinas assíncronas nativas."""
    nome_alvo = destino.strip() if destino and destino.strip() else "Brasil"
    prompt = montar_prompt_guia(
        destino=nome_alvo,
        dias_estadia=dias_estadia,
        estilo_viagem=estilo_viagem,
        clima_info=clima_info,
        atrativos=atrativos,
        gastronomia=gastronomia,
    )

    try:
        texto = await _executar_gemini_async(prompt)
        if texto:
            return texto, {
                "status": "sucesso",
                "modelo": "Google Gemini AI",
                "mensagem": "Guia gerado por IA com sucesso",
                "dias_estadia": dias_estadia,
                "estilo_viagem": estilo_viagem,
            }
    except Exception as exc:
        logger.warning("Erro na orquestração assíncrona de IA: %s", exc)
        return (
            _gerar_guia_fallback(nome_alvo, dias_estadia, estilo_viagem, clima_info),
            {"status": "erro_ia", "mensagem": str(exc)},
        )

    return (
        _gerar_guia_fallback(nome_alvo, dias_estadia, estilo_viagem, clima_info),
        {
            "status": "aviso_fallback",
            "mensagem": "Chave Gemini ausente ou cota excedida.",
            "dias_estadia": dias_estadia,
            "estilo_viagem": estilo_viagem,
        },
    )


async def gerar_guia_ia_stream_async(
    destino: str,
    dias_estadia: int = 1,
    estilo_viagem: str = "cultural",
    clima_info: dict[str, Any] | None = None,
    atrativos: list[str] | None = None,
    gastronomia: list[str] | None = None,
) -> AsyncGenerator[str, None]:
    """Transmite os fragmentos do guia gerado via Server-Sent Events (SSE).

    Caso a chave do Gemini esteja indisponível ou ocorra falha de rede, transmite
    o roteiro fallback estruturado progressivamente para manter a experiência
    fluida de digitação na interface.
    """
    nome_alvo = destino.strip() if destino and destino.strip() else "Brasil"
    prompt = montar_prompt_guia(
        destino=nome_alvo,
        dias_estadia=dias_estadia,
        estilo_viagem=estilo_viagem,
        clima_info=clima_info,
        atrativos=atrativos,
        gastronomia=gastronomia,
    )

    if GEMINI_KEY:
        try:
            client_ai = genai.Client(api_key=GEMINI_KEY)
            for modelo in MODELOS_GEMINI_PREFERENCIAIS:
                try:
                    stream = await client_ai.aio.models.generate_content_stream(
                        model=modelo,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            temperature=0.2,
                            max_output_tokens=600,
                        ),
                    )
                    tem_conteudo = False
                    async for chunk in stream:
                        if chunk.text:
                            tem_conteudo = True
                            yield chunk.text
                    if tem_conteudo:
                        return
                except Exception as exc_modelo:
                    logger.debug(
                        "Tentativa no modelo %s falhou no streaming: %s", modelo, exc_modelo
                    )
                    continue
        except Exception as exc:
            logger.warning(
                "Falha geral no streaming do Gemini: %s. Utilizando fallback progressivo.", exc
            )

    # Fallback progressivo com cadência natural de digitação
    fallback_texto = _gerar_guia_fallback(nome_alvo, dias_estadia, estilo_viagem, clima_info)
    palavras = fallback_texto.split(" ")
    buffer_chunk = []
    for p in palavras:
        buffer_chunk.append(p)
        if len(buffer_chunk) >= 4:
            yield " ".join(buffer_chunk) + " "
            buffer_chunk = []
            await asyncio.sleep(0.02)
    if buffer_chunk:
        yield " ".join(buffer_chunk)


def _gerar_guia_fallback(
    destino: str,
    dias_estadia: int = 1,
    estilo_viagem: str = "cultural",
    clima_info: dict[str, Any] | None = None,
) -> str:
    """Fallback didático offline humanizado, sóbrio, resumido e sem excesso de emojis."""
    dias = max(1, min(5, dias_estadia))
    label_perfil, _ = _obter_dados_perfis(estilo_viagem)
    clima = clima_info or {}
    temperatura = clima.get("temperatura", "28°C")
    condicao = clima.get("condicao", "Ensolarado")

    # Orientação adaptada ao clima com tom natural e conciso
    cond_lower = condicao.lower()
    if any(c in cond_lower for c in ["chuva", "chuvoso", "tempestade", "nublado"]):
        dica_clima = f"Com {condicao.lower()} ({temperatura}), priorize visitas a museus e centros culturais cobertos."
    else:
        dica_clima = f"Com tempo de {condicao.lower()} ({temperatura}), prefira passeios ao ar livre nas primeiras horas da manhã."

    # Monta os blocos de dias resumidos
    if dias == 1:
        bloco_dias = (
            f"Roteiro Sugerido (1 Dia) — Foco em {label_perfil}\n"
            "Manhã: Caminhada pelo centro histórico e visita a ateliês e patrimônios culturais.\n"
            "Tarde: Almoço regional e passeio por parques ou mirantes locais.\n"
            "Noite: Jantar descontraído em polo gastronômico tradicional com culinária típica."
        )
    else:
        linhas = [f"Cronograma Sugerido ({dias} Dias) — Foco em {label_perfil}:"]
        temas = [
            "Centro Histórico e Cultura",
            "Natureza e Mirantes",
            "Artesanato e Mercados",
            "Gastronomia Regional",
            "Passeios Cênicos",
        ]
        for i in range(1, dias + 1):
            tema_atual = temas[i - 1] if i - 1 < len(temas) else f"Exploração de {destino}"
            linhas.append(
                f"\nDia {i} - {tema_atual}\n"
                f"Manhã: Roteiro matutino focado em {label_perfil.lower()} e pontos históricos centrais.\n"
                f"Tarde: Degustação da culinária regional e visita a áreas verdes ou mirantes.\n"
                f"Noite: Jantar acolhedor em restaurante tradicional com receitas autênticas."
            )
        bloco_dias = "\n".join(linhas)

    return (
        f"Identidade e Atmosfera Local\n"
        f"{destino} destaca-se pela rica identidade cultural, acolhimento genuíno e patrimônio histórico singular.\n\n"
        f"{bloco_dias}\n\n"
        f"Tradições Gastronômicas\n"
        f"Destaque para pratos típicos artesanais preparados com ingredientes frescos da região, facilmente encontrados nos mercados municipais e restaurantes tradicionais.\n\n"
        f"Orientações Práticas e Clima\n"
        f"{dica_clima} Use calçados confortáveis para caminhada e mantenha hidratação constante."
    )
