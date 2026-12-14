"""Serviço de Cálculo Inteligente de Custos Rodoviários, Energia (Combustão / EV) e Altimetria/Relevo."""

from __future__ import annotations

import math

from .altimetria_service import (
    analisar_perfil_altimetrico,
    aplicar_altimetria_ao_consumo,
)


def calcular_indicadores_esg(
    distancia_km: float,
    tipo_veiculo: str,
    tipo_combustivel: str | None,
    quantidade_energia: float,
) -> dict:
    """Calcula a pegada de carbono (kg CO2), emissões evitadas e neutralização florestal."""
    # Fatores médios brasileiros (MCTI e Balanço Energético Nacional - BEN/EPE):
    # - Gasolina C (com 27% etanol): ~2.28 kg CO2 / L
    # - Etanol Hidratado (ciclo de vida fóssil líquido): ~0.85 kg CO2 eq / L
    # - Diesel S10: ~2.68 kg CO2 / L
    # - Matriz Elétrica Nacional (SIN): ~0.085 kg CO2 eq / kWh

    if tipo_veiculo == "eletrico":
        fator_kwh = 0.085
        emissao_co2 = round(quantidade_energia * fator_kwh, 1)

        # Referência fóssil para a mesma distância (gasolina padrão 12 km/l)
        litros_gasolina_ref = round(distancia_km / 12.0, 2)
        emissao_ref_gasolina = round(litros_gasolina_ref * 2.28, 1)
        emissao_evitada = max(0.0, round(emissao_ref_gasolina - emissao_co2, 1))
        arvores = max(0.1, round(emissao_co2 / 15.0, 1))
        classificacao = "Excelente (Zero Emissão Direta / Matriz Renovável)"
        descricao = (
            f"Viagem sustentável com matriz limpa: {emissao_co2:.1f} kg CO₂ emitidos. "
            f"Economia evitada de {emissao_evitada:.1f} kg de CO₂ frente a um veículo térmico."
        )
    else:
        comb = (tipo_combustivel or "gasolina").lower()
        if "etanol" in comb or "álcool" in comb or "alcool" in comb:
            fator_l = 0.85
        elif "diesel" in comb:
            fator_l = 2.68
        else:
            fator_l = 2.28  # Gasolina C

        emissao_co2 = round(quantidade_energia * fator_l, 1)
        emissao_evitada = 0.0
        arvores = max(0.1, round(emissao_co2 / 15.0, 1))

        if emissao_co2 <= 25.0:
            classificacao = "Baixa Emissão Rodoviária"
        elif emissao_co2 <= 70.0:
            classificacao = "Moderada Pegada de Carbono"
        else:
            classificacao = "Alta Emissão de Carbono"

        descricao = (
            f"Emissão prevista de {emissao_co2:.1f} kg de CO₂ ({fator_l} kg/L). "
            f"Compensação ecológica estimada em ~{arvores:.1f} árvore(s) nativa(s) durante 1 ano."
        )

    return {
        "emissao_co2_kg": emissao_co2,
        "emissao_evitada_kg": emissao_evitada,
        "arvores_compensacao": arvores,
        "classificacao_esg": classificacao,
        "descricao_esg": descricao,
    }


def calcular_rateio_viagem(
    custo_total: float,
    num_passageiros: int | None,
    origem: str = "",
    destino: str = "",
) -> dict:
    """Calcula divisão de despesas e gera texto pronto para compartilhamento via WhatsApp/Pix."""
    n_pass = max(1, min(8, int(num_passageiros or 1)))
    cota = round(custo_total / n_pass, 2)
    rota_txt = f"{origem} ➔ {destino}" if (origem and destino) else "Viagem"
    msg = (
        f"🚗 *Rateio da Viagem ({rota_txt})*\n"
        f"💰 *Custo Total:* R$ {custo_total:.2f}\n"
        f"👥 *Passageiros:* {n_pass}\n"
        f"💳 *Cota por pessoa:* R$ {cota:.2f}"
    )
    return {
        "num_passageiros": n_pass,
        "cota_por_passageiro": cota,
        "mensagem_compartilhamento": msg,
    }


def calcular_estimativa_custos(
    distancia_km: float,
    tipo_veiculo: str = "combustao",
    tipo_combustivel: str = "gasolina",
    consumo_km_l: float | None = 12.0,
    capacidade_tanque_l: float | None = 50.0,
    preco_litro: float | None = 5.90,
    consumo_km_kwh: float | None = 6.5,
    capacidade_bateria_kwh: float | None = 60.0,
    preco_kwh: float | None = 0.90,
    origem_uf: str | None = None,
    destino_uf: str | None = None,
    num_passageiros: int | None = 1,
    # Parâmetros de Topografia e Altimetria
    cidade_origem: str | None = None,
    cidade_destino: str | None = None,
    pontos_altimetria: list[float] | None = None,
    altitude_origem_m: float | None = None,
    altitude_destino_m: float | None = None,
    ganho_elevacao_m: float | None = None,
    perda_elevacao_m: float | None = None,
    perfil_relevo: str | None = None,
    impacto_consumo_pct: float | None = None,
    desnivel_m: float | None = None,
    descricao_relevo: str | None = None,
) -> dict:
    """Calcula os gastos detalhados de viagem considerando distância e o impacto físico da altimetria no consumo."""
    # 1. Resolução da Altimetria e Relevo
    NOMES_PERFIL_RELEVO = {
        "serra_subida": "Subida de Serra",
        "serra_descida": "Descida de Serra",
        "ondulado": "Terreno Ondulado",
        "plano": "Terreno Plano",
    }

    if impacto_consumo_pct is not None and perfil_relevo is not None:
        desnivel_calc = (
            desnivel_m
            if desnivel_m is not None
            else round((altitude_destino_m or 0.0) - (altitude_origem_m or 0.0), 1)
        )
        desc = (
            descricao_relevo
            if descricao_relevo
            else f"Perfil {NOMES_PERFIL_RELEVO.get(perfil_relevo, perfil_relevo)} ({impacto_consumo_pct:+.1f}% no consumo)."
        )
        alt_min_calc = min(altitude_origem_m or 0.0, altitude_destino_m or 0.0)
        alt_max_calc = max(altitude_origem_m or 0.0, altitude_destino_m or 0.0)
        if pontos_altimetria:
            alt_min_calc = min(alt_min_calc, min(pontos_altimetria))
            alt_max_calc = max(alt_max_calc, max(pontos_altimetria))

        dados_alt = {
            "altitude_origem_m": altitude_origem_m or 0.0,
            "altitude_destino_m": altitude_destino_m or 0.0,
            "altitude_minima_m": round(alt_min_calc, 1),
            "altitude_maxima_m": round(alt_max_calc, 1),
            "desnivel_m": desnivel_calc,
            "desnivel_liquido_m": desnivel_calc,
            "ganho_elevacao_m": ganho_elevacao_m or 0.0,
            "perda_elevacao_m": perda_elevacao_m or 0.0,
            "perfil_relevo": perfil_relevo,
            "impacto_consumo_pct": impacto_consumo_pct,
            "descricao_relevo": desc,
            "pontos_altimetria": pontos_altimetria or [],
        }
    else:
        dados_alt = analisar_perfil_altimetrico(
            altitudes=pontos_altimetria or [],
            distancia_km=distancia_km,
            cidade_origem=cidade_origem or "",
            cidade_destino=cidade_destino or "",
        )

    impacto_alt_pct = dados_alt["impacto_consumo_pct"]

    # 2. Cálculo de Consumo Energético com Correção Altimétrica
    if tipo_veiculo == "eletrico":
        # Veículo Elétrico (EV)
        consumo_nominal = max(0.5, consumo_km_kwh or 6.5)
        capacidade_efetiva = max(10.0, capacidade_bateria_kwh or 60.0)
        preco_efetivo = max(0.1, preco_kwh or 0.90)

        # Aplica ajuste de altimetria (subida consome mais kWh, descida regenera)
        consumo_ajustado = aplicar_altimetria_ao_consumo(
            consumo_base=consumo_nominal,
            tipo_veiculo="eletrico",
            impacto_consumo_pct=impacto_alt_pct,
        )

        energia_kwh = round(distancia_km / consumo_ajustado, 2)
        custo_energia = round(energia_kwh * preco_efetivo, 2)
        autonomia_km = round(capacidade_efetiva * consumo_ajustado, 1)
        recargas = max(0, math.ceil(distancia_km / autonomia_km) - 1)

        custo_total = round(custo_energia, 2)

        dados_eletrico = {
            "distancia_km": distancia_km,
            "tipo_veiculo": "eletrico",
            "tipo_combustivel": "eletricidade",
            "quantidade_energia": energia_kwh,
            "unidade_energia": "kWh",
            "custo_energia": custo_energia,
            "autonomia_estimada_km": autonomia_km,
            "paradas_estimadas": recargas,
            "litros_necessarios": 0.0,
            "custo_combustivel": 0.0,
            "custo_total_estimado": custo_total,
            # Métricas de Altimetria e Relevo
            "altimetria": {
                **dados_alt,
                "consumo_nominal": consumo_nominal,
                "consumo_efetivo_ajustado": consumo_ajustado,
                "consumo_corrigido": consumo_ajustado,
                "unidade_consumo": "km/kWh",
            },
            # Indicadores ESG e Sustentabilidade
            "esg": calcular_indicadores_esg(
                distancia_km=distancia_km,
                tipo_veiculo="eletrico",
                tipo_combustivel="eletricidade",
                quantidade_energia=energia_kwh,
            ),
            # Rateio e Divisão de Despesas por Ocupante
            "rateio": calcular_rateio_viagem(
                custo_total=custo_total,
                num_passageiros=num_passageiros,
                origem=cidade_origem or "",
                destino=cidade_destino or "",
            ),
        }

        # Projeção comparativa de combustão
        c_comb_nom = max(1.0, consumo_km_l or 12.0)
        c_comb_cap = max(5.0, capacidade_tanque_l or 50.0)
        c_comb_preco = max(0.5, preco_litro or 5.90)
        c_comb_ajust = aplicar_altimetria_ao_consumo(
            consumo_base=c_comb_nom,
            tipo_veiculo="combustao",
            impacto_consumo_pct=impacto_alt_pct,
        )
        comb_litros = round(distancia_km / c_comb_ajust, 2)
        comb_custo = round(comb_litros * c_comb_preco, 2)
        comb_autonomia = round(c_comb_cap * c_comb_ajust, 1)
        comb_paradas = max(0, math.ceil(distancia_km / comb_autonomia) - 1)
        comb_total_est = round(comb_custo, 2)
        dados_combustao_proj = {
            "distancia_km": distancia_km,
            "tipo_veiculo": "combustao",
            "tipo_combustivel": tipo_combustivel or "gasolina",
            "quantidade_energia": comb_litros,
            "unidade_energia": "L",
            "custo_energia": comb_custo,
            "autonomia_estimada_km": comb_autonomia,
            "paradas_estimadas": comb_paradas,
            "litros_necessarios": comb_litros,
            "custo_combustivel": comb_custo,
            "custo_total_estimado": comb_total_est,
            "altimetria": {
                **dados_alt,
                "consumo_nominal": c_comb_nom,
                "consumo_efetivo_ajustado": c_comb_ajust,
                "consumo_corrigido": c_comb_ajust,
                "unidade_consumo": "km/l",
            },
            "esg": calcular_indicadores_esg(
                distancia_km=distancia_km,
                tipo_veiculo="combustao",
                tipo_combustivel=tipo_combustivel or "gasolina",
                quantidade_energia=comb_litros,
            ),
            "rateio": calcular_rateio_viagem(
                custo_total=comb_total_est,
                num_passageiros=num_passageiros,
                origem=cidade_origem or "",
                destino=cidade_destino or "",
            ),
        }

        dados_eletrico["combustao"] = dados_combustao_proj
        dados_eletrico["eletrico"] = dados_eletrico
        return dados_eletrico

    # Veículo a Combustão (Padrão)
    consumo_nominal = max(1.0, consumo_km_l or 12.0)
    capacidade_efetiva = max(5.0, capacidade_tanque_l or 50.0)
    preco_efetivo = max(0.5, preco_litro or 5.90)

    # Aplica ajuste de altimetria (subida gasta mais gasolina, descida reduz com cut-off)
    consumo_ajustado = aplicar_altimetria_ao_consumo(
        consumo_base=consumo_nominal,
        tipo_veiculo="combustao",
        impacto_consumo_pct=impacto_alt_pct,
    )

    litros = round(distancia_km / consumo_ajustado, 2)
    custo_combustivel = round(litros * preco_efetivo, 2)
    autonomia_km = round(capacidade_efetiva * consumo_ajustado, 1)
    abastecimentos = max(0, math.ceil(distancia_km / autonomia_km) - 1)

    custo_total = round(custo_combustivel, 2)

    dados_combustao = {
        "distancia_km": distancia_km,
        "tipo_veiculo": "combustao",
        "tipo_combustivel": tipo_combustivel or "gasolina",
        "quantidade_energia": litros,
        "unidade_energia": "L",
        "custo_energia": custo_combustivel,
        "autonomia_estimada_km": autonomia_km,
        "paradas_estimadas": abastecimentos,
        "litros_necessarios": litros,
        "custo_combustivel": custo_combustivel,
        "custo_total_estimado": custo_total,
        "altimetria": {
            **dados_alt,
            "consumo_nominal": consumo_nominal,
            "consumo_efetivo_ajustado": consumo_ajustado,
            "consumo_corrigido": consumo_ajustado,
            "unidade_consumo": "km/l",
        },
        "esg": calcular_indicadores_esg(
            distancia_km=distancia_km,
            tipo_veiculo="combustao",
            tipo_combustivel=tipo_combustivel or "gasolina",
            quantidade_energia=litros,
        ),
        "rateio": calcular_rateio_viagem(
            custo_total=custo_total,
            num_passageiros=num_passageiros,
            origem=cidade_origem or "",
            destino=cidade_destino or "",
        ),
    }

    # Projeção espelhada de VE para visão comparativa
    c_ev_nom = max(0.5, consumo_km_kwh or 6.5)
    c_ev_cap = max(10.0, capacidade_bateria_kwh or 60.0)
    c_ev_preco = max(0.1, preco_kwh or 0.90)
    c_ev_ajust = aplicar_altimetria_ao_consumo(
        consumo_base=c_ev_nom,
        tipo_veiculo="eletrico",
        impacto_consumo_pct=impacto_alt_pct,
    )
    ev_kwh = round(distancia_km / c_ev_ajust, 2)
    ev_custo_e = round(ev_kwh * c_ev_preco, 2)
    ev_autonomia = round(c_ev_cap * c_ev_ajust, 1)
    ev_paradas = max(0, math.ceil(distancia_km / ev_autonomia) - 1)
    ev_total_est = round(ev_custo_e, 2)
    dados_eletrico = {
        "distancia_km": distancia_km,
        "tipo_veiculo": "eletrico",
        "tipo_combustivel": "eletricidade",
        "quantidade_energia": ev_kwh,
        "unidade_energia": "kWh",
        "custo_energia": ev_custo_e,
        "autonomia_estimada_km": ev_autonomia,
        "paradas_estimadas": ev_paradas,
        "litros_necessarios": 0.0,
        "custo_combustivel": 0.0,
        "custo_total_estimado": ev_total_est,
        "altimetria": {
            **dados_alt,
            "consumo_nominal": c_ev_nom,
            "consumo_efetivo_ajustado": c_ev_ajust,
            "consumo_corrigido": c_ev_ajust,
            "unidade_consumo": "km/kWh",
        },
        "esg": calcular_indicadores_esg(
            distancia_km=distancia_km,
            tipo_veiculo="eletrico",
            tipo_combustivel="eletricidade",
            quantidade_energia=ev_kwh,
        ),
        "rateio": calcular_rateio_viagem(
            custo_total=ev_total_est,
            num_passageiros=num_passageiros,
            origem=cidade_origem or "",
            destino=cidade_destino or "",
        ),
    }

    dados_combustao["combustao"] = dados_combustao
    dados_combustao["eletrico"] = dados_eletrico
    return dados_combustao
