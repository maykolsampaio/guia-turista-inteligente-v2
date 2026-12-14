"""Testes automatizados de roteiros e concorrência no FastAPI."""

import pytest
import re
from app.core.config import settings
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_login_visitante():
    """Valida a criação de sessão temporária de visitante com TTL de 2 horas."""
    resposta = client.post("/api/v1/auth/visitante")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["sucesso"] is True
    assert dados["usuario"]["e_visitante"] is True
    assert dados["usuario"]["ttl_segundos"] == 7200
    assert dados["usuario"]["criado_em"] is not None


def test_planejar_roteiro_concorrente():
    """Valida o endpoint de roteiro com normalização de UF e retorno consolidado."""
    payload = {
        "origem_cidade": "Teresina",
        "origem_uf": "pi",
        "destino_cidade": "Parnaíba",
        "destino_uf": "pi",
    }
    resposta = client.post("/api/v1/roteiros/planejar", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert "clima" in dados
    assert "percurso" in dados
    assert "guia_turistico" in dados
    assert dados["origem_coords"]["nome_formatado"] != ""


def test_rejeicao_uf_invalida_pydantic():
    """Valida que UFs fora do contrato Pydantic geram HTTP 422."""
    payload = {
        "origem_cidade": "Teresina",
        "origem_uf": "PIAUI",  # Excede max_length=2
        "destino_cidade": "Parnaíba",
        "destino_uf": "PI",
    }
    resposta = client.post("/api/v1/roteiros/planejar", json=payload)
    assert resposta.status_code == 422


def test_obter_metricas_telemetria():
    """Valida o endpoint de métricas e telemetria."""
    resposta = client.get("/api/v1/telemetria/metricas")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["status"] == "operacional"
    assert "total_roteiros_sistema" in dados
    assert "total_roteiros_gerados" in dados
    assert dados["total_roteiros_sistema"] >= 0


def test_contar_total_roteiros_sistema_apenas_usuarios_logados():
    """Valida que o total consolidado de roteiros no sistema considera apenas usuários logados."""
    from app.services.storage_service import (
        contar_total_roteiros_sistema,
        excluir_viagem_usuario,
        salvar_nova_viagem,
    )

    total_antes = contar_total_roteiros_sistema()

    # Roteiro de visitante NÃO deve alterar o total global de usuários logados
    salvar_nova_viagem(
        "visitante-teste-telemetria", {"id": "rot-vis-1", "origem": "A", "destino": "B"}
    )
    assert contar_total_roteiros_sistema() == total_antes

    # Roteiro de usuário logado DEVE alterar o total global
    salvar_nova_viagem(
        "usuario-logado-telemetria", {"id": "rot-log-1", "origem": "A", "destino": "B"}
    )
    assert contar_total_roteiros_sistema() == total_antes + 1

    # Limpeza dos dados criados no teste
    excluir_viagem_usuario("usuario-logado-telemetria", "rot-log-1")
    excluir_viagem_usuario("visitante-teste-telemetria", "rot-vis-1")
    assert contar_total_roteiros_sistema() == total_antes


def test_calculadora_custos_viagem_combustao_isento():
    """Valida cálculo de combustível e isenção de pedágio em rota interna no PI (ex: Piripiri a Teresina)."""
    payload = {
        "distancia_km": 178.0,
        "tipo_veiculo": "combustao",
        "tipo_combustivel": "gasolina",
        "consumo_km_l": 12.0,
        "capacidade_tanque_l": 50.0,
        "preco_litro": 5.90,
        "origem_uf": "PI",
        "destino_uf": "PI",
    }
    resposta = client.post("/api/v1/roteiros/custos", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["quantidade_energia"] > 0
    assert dados["custo_total_estimado"] == dados["custo_energia"]


def test_calculadora_custos_veiculo_eletrico():
    """Valida o cálculo estimativo de recarga e consumo para veículo 100% elétrico (EV)."""
    payload = {
        "distancia_km": 400.0,
        "tipo_veiculo": "eletrico",
        "consumo_km_kwh": 6.0,
        "capacidade_bateria_kwh": 60.0,
        "preco_kwh": 0.90,
        "origem_uf": "SP",
        "destino_uf": "RJ",
    }
    resposta = client.post("/api/v1/roteiros/custos", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["tipo_veiculo"] == "eletrico"
    assert dados["unidade_energia"] == "kWh"
    assert dados["quantidade_energia"] > 0
    assert dados["custo_total_estimado"] == dados["custo_energia"]


def test_cabecalho_telemetria_process_time():
    """Valida que o middleware de telemetria injeta X-Process-Time."""
    resposta = client.get("/docs")
    assert resposta.status_code == 200
    assert "x-process-time" in resposta.headers


def test_calculadora_custos_subida_de_serra():
    """Valida que trechos com subida de serra (ex: Piripiri 170m -> Pedro II 600m) aumentam o consumo de combustível."""
    payload = {
        "distancia_km": 52.0,
        "tipo_veiculo": "combustao",
        "tipo_combustivel": "gasolina",
        "consumo_km_l": 12.0,
        "capacidade_tanque_l": 50.0,
        "preco_litro": 5.90,
        "origem_uf": "PI",
        "destino_uf": "PI",
        "cidade_origem": "Piripiri",
        "cidade_destino": "Pedro II",
    }
    resposta = client.post("/api/v1/roteiros/custos", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["altimetria"] is not None
    alt = dados["altimetria"]
    assert alt["perfil_relevo"] == "serra_subida"
    assert alt["impacto_consumo_pct"] > 0  # Consumo aumenta (+10% a +25%)
    assert alt["consumo_efetivo_ajustado"] < alt["consumo_nominal"]  # km/l diminui
    assert dados["quantidade_energia"] > (52.0 / 12.0)  # Gasta mais litros que o nominal


def test_calculadora_custos_descida_de_serra():
    """Valida que trechos com descida de serra (ex: Pedro II 600m -> Piripiri 170m) reduzem o consumo de combustível."""
    payload = {
        "distancia_km": 52.0,
        "tipo_veiculo": "combustao",
        "tipo_combustivel": "gasolina",
        "consumo_km_l": 12.0,
        "capacidade_tanque_l": 50.0,
        "preco_litro": 5.90,
        "origem_uf": "PI",
        "destino_uf": "PI",
        "cidade_origem": "Pedro II",
        "cidade_destino": "Piripiri",
    }
    resposta = client.post("/api/v1/roteiros/custos", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["altimetria"] is not None
    alt = dados["altimetria"]
    assert alt["perfil_relevo"] == "serra_descida"
    assert alt["impacto_consumo_pct"] < 0  # Economia de combustível (-8% a -18%)
    assert alt["consumo_efetivo_ajustado"] > alt["consumo_nominal"]  # km/l aumenta (mais econômico)
    assert dados["quantidade_energia"] < (52.0 / 12.0)  # Gasta menos litros que o nominal


def test_telemetria_sessao_e_gargalos():
    """Valida o endpoint POST de sessão e a presença de métricas de gargalo no GET."""
    payload_sessao = {
        "user_id": "prof-Instrutor",
        "user_nome": "Instrutor Exemplo",
        "modo_auth": "google",
        "tempo_inicio": 1728900000.0,
        "tempo_total_sessao_segundos": 125.4,
        "tipo_conexao": "wifi",
        "rtt_ms": 32,
        "downlink_mbps": 100.0,
        "status_rede": "Excelente",
    }
    resp_post = client.post("/api/v1/telemetria/sessao", json=payload_sessao)
    assert resp_post.status_code == 200
    dados_post = resp_post.json()
    assert dados_post["status"] == "registrado"
    assert dados_post["dados"]["user_id"] == "prof-Instrutor"

    # Valida métricas enriquecidas
    resp_get = client.get("/api/v1/telemetria/metricas", headers={"x-user-id": "prof-Instrutor"})
    assert resp_get.status_code == 200
    metricas = resp_get.json()
    assert "gargalos_detectados" in metricas
    assert isinstance(metricas["gargalos_detectados"], list)
    assert "sessao_usuario" in metricas
    assert metricas["sessao_usuario"]["user_nome"] == "Instrutor Exemplo"


def test_telemetria_identificacao_api_mais_lenta_e_diferenciacao_servidor():
    """Valida que a telemetria identifica qual API mais demorou e não acusa o servidor por latência externa."""
    from app.routers.telemetria import registrar_telemetria_viagem

    # Caso 1: Latência externa alta com Gemini IA sendo a mais lenta e servidor saudável
    registrar_telemetria_viagem(
        origem="Piripiri",
        destino="Belo Horizonte",
        tempo_total_ms=7709.4,
        etapas_ms={
            "geocodificacao_ms": 350.0,
            "servicos_concorrentes_ms": 7350.0,
            "clima_ms": 210.0,
            "roteamento_ms": 1450.0,
            "ia_gemini_ms": 6050.0,
            "servidor_processamento_ms": 9.4,
        },
        user_id="prof-Instrutor",
    )

    resp = client.get("/api/v1/telemetria/metricas", headers={"x-user-id": "prof-Instrutor"})
    assert resp.status_code == 200
    metricas = resp.json()
    diag = metricas.get("diagnostico_gargalo")
    assert diag is not None
    assert diag["origem"] == "api_externa"
    assert "APIs Externas" in diag["titulo"]
    assert diag["servidor_saudavel"] is True
    assert diag["api_mais_lenta"]["nome"] == "Google Gemini (IA)"
    assert diag["api_mais_lenta"]["tempo_ms"] == 6050.0

    # Confirma que os avisos informam a API mais lenta e atestam que o servidor está saudável
    gargalos_texto = " ".join(metricas["gargalos_detectados"])
    assert "Google Gemini (IA)" in gargalos_texto
    assert "Servidor FastAPI Saudável" in gargalos_texto
    assert "Gargalo no Servidor:" not in gargalos_texto

    # Caso 2: Gargalo genuíno de processamento interno no servidor (> 1000ms)
    registrar_telemetria_viagem(
        origem="Teresina",
        destino="Parnaíba",
        tempo_total_ms=1800.0,
        etapas_ms={
            "geocodificacao_ms": 100.0,
            "servicos_concorrentes_ms": 200.0,
            "clima_ms": 50.0,
            "roteamento_ms": 150.0,
            "ia_gemini_ms": 50.0,
            "servidor_processamento_ms": 1500.0,
        },
        user_id="prof-Instrutor",
    )
    resp_serv = client.get("/api/v1/telemetria/metricas", headers={"x-user-id": "prof-Instrutor"})
    assert resp_serv.status_code == 200
    diag_serv = resp_serv.json().get("diagnostico_gargalo")
    assert diag_serv is not None
    assert diag_serv["origem"] == "servidor"
    assert "Gargalo no Servidor" in diag_serv["titulo"]
    assert diag_serv["servidor_saudavel"] is False


def test_persistencia_e_expiracao_visitante():
    """Valida o ciclo de vida e a exclusão controlada dos dados de visitante."""
    from datetime import datetime, timedelta

    from app.services.storage_service import (
        carregar_viagens_usuario,
        salvar_nova_viagem,
    )

    visitante_teste = "visitante-test-expiracao"

    # 1. Salva um roteiro recente (dentro de 2h)
    roteiro_recente = {
        "id": "rot-recente",
        "criado_em": datetime.now().isoformat(),
        "origem": "Teresina",
        "destino": "Parnaíba",
    }
    salvar_nova_viagem(visitante_teste, roteiro_recente)

    # 2. Salva um roteiro expirado (criado há 3 horas)
    dt_antiga = datetime.now() - timedelta(hours=3)
    roteiro_antigo = {
        "id": "rot-antigo",
        "criado_em": dt_antiga.isoformat(),
        "origem": "Teresina",
        "destino": "Luís Correia",
    }
    salvar_nova_viagem(visitante_teste, roteiro_antigo)

    # 3. carregar_viagens_usuario deve expurgar o roteiro de 3h e manter apenas o recente
    viagens = carregar_viagens_usuario(visitante_teste)
    ids_retornados = [v["id"] for v in viagens]
    assert "rot-recente" in ids_retornados
    assert "rot-antigo" not in ids_retornados

    # 4. Excluir via endpoint DELETE /api/v1/auth/visitante/{user_id}
    resp_del = client.delete(f"/api/v1/auth/visitante/{visitante_teste}")
    assert resp_del.status_code == 200
    assert resp_del.json()["sucesso"] is True

    # 5. Verifica que todos os dados do visitante foram limpos
    viagens_apos_del = carregar_viagens_usuario(visitante_teste)
    assert len(viagens_apos_del) == 0

    # 6. Teste de purga geral
    resp_purga = client.post("/api/v1/auth/visitante/limpar-expirados")
    assert resp_purga.status_code == 200
    assert "total_purgados" in resp_purga.json()

    # 7. Teste de encerramento de sessão via POST (compatível com navigator.sendBeacon ao fechar aba/navegador)
    visitante_beacon = "visitante-beacon-test"
    salvar_nova_viagem(
        visitante_beacon,
        {
            "id": "rot-b",
            "criado_em": datetime.now().isoformat(),
            "origem": "Teresina",
            "destino": "Parnaíba",
        },
    )
    assert len(carregar_viagens_usuario(visitante_beacon)) == 1
    resp_beacon = client.post(f"/api/v1/auth/visitante/{visitante_beacon}/encerrar")
    assert resp_beacon.status_code == 200
    assert resp_beacon.json()["sucesso"] is True
    assert len(carregar_viagens_usuario(visitante_beacon)) == 0


def test_bloqueio_multiplos_cliques_409():
    """Valida que cliques múltiplos concorrentes para a mesma viagem resultam em HTTP 409 Conflict."""
    from app.routers.roteiros import REQUISICOES_ATIVAS

    chave_teste = "visitante-bloqueio:teresina_pi->parnaíba_pi"
    REQUISICOES_ATIVAS.add(chave_teste)
    try:
        payload = {
            "origem_cidade": "Teresina",
            "origem_uf": "PI",
            "destino_cidade": "Parnaíba",
            "destino_uf": "PI",
        }
        resposta = client.post(
            "/api/v1/roteiros/planejar",
            json=payload,
            headers={"x-user-id": "visitante-bloqueio"},
        )
        assert resposta.status_code == 409
        dados = resposta.json()
        assert "Já existe uma requisição em andamento" in dados["detail"]
    finally:
        REQUISICOES_ATIVAS.discard(chave_teste)


def test_cancelamento_requisicao_e_descarte_viagem_incompleta():
    """Valida que requisição cancelada (cliente desconectado) gera HTTP 499 e não persiste viagem incompleta."""
    from unittest.mock import AsyncMock, patch

    from app.services.storage_service import carregar_viagens_usuario

    user_teste = "visitante-teste-cancelamento"
    payload = {
        "origem_cidade": "Teresina",
        "origem_uf": "PI",
        "destino_cidade": "Parnaíba",
        "destino_uf": "PI",
    }

    with patch("starlette.requests.Request.is_disconnected", new_callable=AsyncMock) as mock_disc:
        mock_disc.return_value = True
        resposta = client.post(
            "/api/v1/roteiros/planejar",
            json=payload,
            headers={"x-user-id": user_teste},
        )
        assert resposta.status_code == 499
        assert "cancelada pelo cliente" in resposta.json()["detail"]

    # Garante que nenhuma viagem incompleta foi salva
    viagens = carregar_viagens_usuario(user_teste)
    assert len(viagens) == 0


def test_cancelamento_mapa_rota_cliente_desconectado():
    """Valida que requisição de mapa cancelada (desconectada) retorna HTTP 499."""
    from unittest.mock import AsyncMock, patch

    payload = {
        "origem_cidade": "Teresina",
        "origem_uf": "PI",
        "destino_cidade": "Parnaíba",
        "destino_uf": "PI",
        "tipo_veiculo": "combustao",
    }
    with patch("starlette.requests.Request.is_disconnected", new_callable=AsyncMock) as mock_disc:
        mock_disc.return_value = True
        resposta = client.post("/api/v1/roteiros/mapa-rota", json=payload)
        assert resposta.status_code == 499
        assert "cancelada pelo cliente" in resposta.json()["detail"]


def test_validacao_pydantic_higienizacao_cidade_e_uf():
    """Valida que o schema Pydantic higieniza sufixos de UF e espaços antes da validação."""
    from app.schemas.roteiros import MapaRotaRequest, RoteiroRequest

    req = RoteiroRequest(
        origem_cidade="Piripiri - PI",
        origem_uf=" pi ",
        destino_cidade="Ubajara, CE",
        destino_uf="ce",
    )
    assert req.origem_cidade == "Piripiri"
    assert req.origem_uf == "PI"
    assert req.destino_cidade == "Ubajara"
    assert req.destino_uf == "CE"

    mapa_req = MapaRotaRequest(
        origem_cidade="São Paulo - SP",
        origem_uf=" sp ",
        destino_cidade="Rio de Janeiro (RJ)",
        destino_uf="rj",
    )
    assert mapa_req.origem_cidade == "São Paulo"
    assert mapa_req.origem_uf == "SP"
    assert mapa_req.destino_cidade == "Rio de Janeiro"
    assert mapa_req.destino_uf == "RJ"


def test_geolocalizacao_cidades_com_separadores_e_uf_redundante():
    """Valida que o endpoint de mapa e roteiro não quebram com Pydantic 422 quando cidade tem traço/UF."""
    payload = {
        "origem_cidade": "Piripiri - PI",
        "origem_uf": "PI",
        "destino_cidade": "Pedro II - PI",
        "destino_uf": "PI",
        "tipo_veiculo": "combustao",
    }
    resposta = client.post("/api/v1/roteiros/mapa-rota", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["lat_origem"] != 0.0
    assert dados["lat_destino"] != 0.0
    assert dados["distancia_km"] > 0


def test_rota_fallback_geodesica_quando_osrm_falha():
    """Valida que mesmo quando o provedor OSRM falha por timeout ou indisponibilidade, a rota defensiva é gerada."""
    from unittest.mock import patch

    with patch("app.services.rota_service.OSRM_URL", "https://servidor-inexistente.osrm.local"):
        payload = {
            "origem_cidade": "Piripiri",
            "origem_uf": "PI",
            "destino_cidade": "Ubajara",
            "destino_uf": "CE",
            "tipo_veiculo": "combustao",
        }
        resposta = client.post("/api/v1/roteiros/mapa-rota", json=payload)
        assert resposta.status_code == 200
        dados = resposta.json()
        assert dados["distancia_km"] > 0
        assert len(dados["geometria"]) > 0


def test_cors_sem_wildcard_com_credentials():
    """Valida que a política de CORS não utiliza wildcard '*' com credentials ativos."""
    from app.main import ORIGENS_PERMITIDAS

    assert "*" not in ORIGENS_PERMITIDAS
    assert "http://localhost:5173" in ORIGENS_PERMITIDAS


def test_verificar_api_key_tempo_constante_e_rejeicao():
    """Valida que o webhook administrativo rejeita acessos sem ou com API key incorreta."""
    # Sem header -> 401
    res_sem = client.post("/api/v1/telemetria/webhook-teste")
    assert res_sem.status_code == 401

    # Com chave inválida -> 401
    res_inv = client.post(
        "/api/v1/telemetria/webhook-teste",
        headers={"X-API-Key": "chave-incorreta-ataque"},
    )
    assert res_inv.status_code == 401

    # Com chave válida -> 200
    res_ok = client.post(
        "/api/v1/telemetria/webhook-teste",
        headers={"X-API-Key": settings.sistema_api_key},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["sucesso"] is True


def test_token_sessao_assinatura_hmac_e_expiracao():
    """Valida integridade criptográfica, rejeição de adulterações e expiração do token de sessão."""
    from app.core.dependencies import gerar_token_sessao, verificar_token_sessao

    # Token válido
    token = gerar_token_sessao("user-seguro-123", e_visitante=False, ttl_segundos=3600)
    dados = verificar_token_sessao(token)
    assert dados is not None
    assert dados["sub"] == "user-seguro-123"

    # Token adulterado (tampered) deve ser sumariamente rejeitado
    partes = token.split(".")
    token_adulterado = f"{partes[0]}adulterado.{partes[1]}"
    assert verificar_token_sessao(token_adulterado) is None

    # Token expirado (TTL negativo) deve retornar None
    token_expirado = gerar_token_sessao("user-expirado", ttl_segundos=-10)
    assert verificar_token_sessao(token_expirado) is None


def test_sanitizacao_user_id_contra_path_traversal():
    """Valida que IDs de usuário contendo caracteres maliciosos (path traversal ou injeção) são rejeitados."""
    # Tentativa de Path Traversal
    res = client.get(
        "/api/v1/roteiros/minhas-viagens",
        headers={"X-User-Id": "../../etc/passwd"},
    )
    assert res.status_code == 400
    assert "Identificador de usuário inválido" in res.json()["detail"]

    # Tentativa de XSS / injeção de tags
    res_xss = client.delete(
        "/api/v1/auth/visitante/<script>alert(1)</script>",
    )
    assert res_xss.status_code == 400


def test_autenticacao_bearer_token_e_login_response():
    """Valida que o login devolve token_acesso e que endpoints aceitam Authorization Bearer."""
    # Login visitante gera token assinado
    res_login = client.post("/api/v1/auth/visitante")
    assert res_login.status_code == 200
    corpo = res_login.json()
    assert "token_acesso" in corpo
    assert corpo["token_acesso"] is not None

    token = corpo["token_acesso"]
    # Chamada autenticada com Bearer Token
    res_viagens = client.get(
        "/api/v1/roteiros/minhas-viagens",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res_viagens.status_code == 200
    assert isinstance(res_viagens.json(), list)


def test_lifespan_gerenciamento_pool_http():
    """Valida o ciclo de vida da aplicação: inicialização do pool HTTP no startup e encerramento no shutdown."""
    import httpx

    with TestClient(app) as tc:
        assert hasattr(app.state, "http_client")
        cliente_ativo = app.state.http_client
        assert isinstance(cliente_ativo, httpx.AsyncClient)
        assert cliente_ativo.timeout.connect == 5.0
        assert cliente_ativo.timeout.read == 15.0

        # Faz requisição para validar que o pool atende adequadamente
        res = tc.get("/")
        assert res.status_code == 200

    # Após o shutdown do TestClient, o pool compartilhado deve estar fechado
    assert cliente_ativo.is_closed is True


def test_planejar_roteiro_multi_dias_e_estilo():
    """Valida o planejamento de roteiro com múltiplos dias e estilo customizado."""
    payload = {
        "origem_cidade": "Teresina",
        "origem_uf": "PI",
        "destino_cidade": "Parnaíba",
        "destino_uf": "PI",
        "dias_estadia": 3,
        "estilo_viagem": "ecoturismo",
    }
    resposta = client.post("/api/v1/roteiros/planejar", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["dias_estadia"] == 3
    assert dados["estilo_viagem"] == "ecoturismo"
    assert "guia_turistico" in dados
    assert (
        "DIA" in dados["guia_turistico"].upper() or "ECOTURISMO" in dados["guia_turistico"].upper()
    )


def test_planejar_roteiro_multiplos_estilos_checkbox():
    """Valida o planejamento de roteiro com múltiplos perfis de viajante selecionados (checkbox de 1 a todos)."""
    payload = {
        "origem_cidade": "Teresina",
        "origem_uf": "PI",
        "destino_cidade": "Parnaíba",
        "destino_uf": "PI",
        "dias_estadia": 2,
        "estilo_viagem": "cultural,gastronomico",
    }
    resposta = client.post("/api/v1/roteiros/planejar", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["dias_estadia"] == 2
    assert dados["estilo_viagem"] == "cultural,gastronomico"
    assert "guia_turistico" in dados
    guia_upper = dados["guia_turistico"].upper()
    assert "CULTURAL" in guia_upper or "GASTRONÔMICO" in guia_upper or "HISTÓRICO" in guia_upper


def test_rejeicao_dias_estadia_fora_do_intervalo():
    """Valida que dias_estadia fora do intervalo [1, 5] gera erro HTTP 422."""
    # Menor que 1
    res1 = client.post(
        "/api/v1/roteiros/planejar",
        json={
            "origem_cidade": "Teresina",
            "origem_uf": "PI",
            "destino_cidade": "Parnaíba",
            "destino_uf": "PI",
            "dias_estadia": 0,
        },
    )
    assert res1.status_code == 422

    # Maior que 5
    res2 = client.post(
        "/api/v1/roteiros/planejar",
        json={
            "origem_cidade": "Teresina",
            "origem_uf": "PI",
            "destino_cidade": "Parnaíba",
            "destino_uf": "PI",
            "dias_estadia": 7,
        },
    )
    assert res2.status_code == 422


def test_stream_guia_ia_sse():
    """Valida o endpoint de Server-Sent Events (SSE) transmitindo chunks text/event-stream."""
    payload = {
        "destino": "Parnaíba",
        "dias_estadia": 2,
        "estilo_viagem": "gastronomico",
        "temperatura": "30°C",
        "condicao_clima": "Ensolarado",
    }
    with client.stream("POST", "/api/v1/roteiros/stream-guia", json=payload) as resposta:
        assert resposta.status_code == 200
        assert "text/event-stream" in resposta.headers["content-type"]
        linhas = []
        for line in resposta.iter_lines():
            if line:
                linhas.append(line)
        assert len(linhas) > 0
        assert any("data:" in linha for linha in linhas)


def test_persistencia_atomica_e_recuperacao_backup(tmp_path):
    """Valida gravação atômica via os.replace e recuperação automática por backup se o JSON for corrompido."""
    from app.services.storage_service import _carregar_json_seguro, _gravar_json_atomico

    arquivo_teste = tmp_path / "teste_viagens.json"
    dados_iniciais = {"usuarios": {"user-1": {"nome": "Maria", "roteiros": [{"id": "rot-10"}]}}}

    # 1. Gravação atômica inicial
    _gravar_json_atomico(arquivo_teste, dados_iniciais)
    assert arquivo_teste.exists()
    assert _carregar_json_seguro(arquivo_teste, {}) == dados_iniciais

    # 2. Segunda gravação atômica (deve criar backup .bak automático)
    dados_atualizados = {
        "usuarios": {"user-1": {"nome": "Maria", "roteiros": [{"id": "rot-10"}, {"id": "rot-11"}]}}
    }
    _gravar_json_atomico(arquivo_teste, dados_atualizados)
    caminho_bak = arquivo_teste.with_suffix(".json.bak")
    assert caminho_bak.exists()

    # 3. Simula corrupção física do arquivo principal (ex: queda de energia ou corte súbito de escrita)
    with open(arquivo_teste, "w", encoding="utf-8") as f:
        f.write("{ json_incompleto_corrompido: [123, ")

    # 4. _carregar_json_seguro deve detectar a corrupção, isolar e restaurar a partir de .bak
    dados_recuperados = _carregar_json_seguro(arquivo_teste, {})
    assert dados_recuperados == dados_iniciais or dados_recuperados == dados_atualizados
    assert len(dados_recuperados["usuarios"]["user-1"]["roteiros"]) >= 1


def test_concorrencia_massiva_gravacao_e_leitura_async():
    """Valida concorrência assíncrona massiva sem race conditions nem corrupção de arquivo."""
    import asyncio

    from app.services.storage_service import (
        carregar_viagens_usuario_async,
        excluir_viagem_usuario_async,
        salvar_nova_viagem_async,
    )

    user_teste = "user-concorrencia-massiva"

    async def tarefa_concorrente(idx: int):
        roteiro = {
            "id": f"rot-conc-{idx}",
            "origem": "Teresina",
            "destino": f"Destino-{idx}",
            "criado_em": "2026-10-18T00:00:00",
        }
        await salvar_nova_viagem_async(user_teste, roteiro)
        viagens = await carregar_viagens_usuario_async(user_teste)
        assert len(viagens) > 0
        return len(viagens)

    async def executar_carga():
        # Dispara 15 tarefas concorrentes simulando múltiplos clientes simultâneos
        tarefas = [tarefa_concorrente(i) for i in range(15)]
        resultados = await asyncio.gather(*tarefas)
        assert len(resultados) == 15

        # Valida que todos os 15 roteiros foram persistidos sem perda
        viagens_finais = await carregar_viagens_usuario_async(user_teste)
        assert len(viagens_finais) >= 15

        # Limpeza defensiva
        for i in range(15):
            await excluir_viagem_usuario_async(user_teste, f"rot-conc-{i}")

    asyncio.run(executar_carga())


def test_seguranca_teto_memoria_e_purga_sessoes():
    """Valida proteção contra DoS / vazamento de memória (CWE-400) com teto máximo de 100 sessões e purga."""
    from app.routers.telemetria import ESTATISTICAS_SISTEMA, MAX_SESSOES_ATIVAS_MEMORIA

    sessoes = ESTATISTICAS_SISTEMA["sessoes_ativas"]
    sessoes.clear()

    # Registra 110 sessões sintéticas
    for idx in range(110):
        payload = {
            "user_id": f"usuario-teste-{idx}",
            "tempo_inicio": 1000.0 + idx,
            "tempo_total_sessao_segundos": 10.0,
        }
        res = client.post("/api/v1/telemetria/sessao", json=payload)
        assert res.status_code == 200

    # Não pode ultrapassar o teto defensivo de memória
    assert len(sessoes) <= MAX_SESSOES_ATIVAS_MEMORIA
    # Limpeza
    sessoes.clear()


def test_seguranca_config_sem_chaves_hardcoded():
    """Valida que nenhuma chave secreta do Gemini ou Google Client ID está exposta no código (CWE-798)."""
    import inspect

    from app.core import config

    codigo_fonte = inspect.getsource(config)
    assert not re.search(
        r"(?is)(?:secret_key|sistema_api_key|support_api_key)\s*:\s*str\s*=\s*Field\(\s*default\s*=\s*['\"][^'\"]{8,}['\"]",
        codigo_fonte,
    )
    assert "default_factory=lambda: secrets.token_urlsafe(32)" in codigo_fonte


def test_seguranca_sanitizacao_user_id_telemetria():
    """Valida que IDs de usuário contendo caracteres maliciosos são rejeitados no endpoint de telemetria."""
    payload_malicioso = {
        "user_id": "../../etc/passwd",
        "tempo_inicio": 1000.0,
        "tempo_total_sessao_segundos": 5.0,
    }
    res = client.post("/api/v1/telemetria/sessao", json=payload_malicioso)
    assert res.status_code == 400
    assert "Identificador de usuário inválido" in res.json()["detail"]


def test_cache_memoria_ttl_acertos_e_expiracao():
    """Valida o funcionamento do CacheMemoriaTTL com expiração, hits, misses e descarte LRU."""
    import asyncio

    from app.core.cache import CacheMemoriaTTL

    async def _fluxo_teste():
        cache = CacheMemoriaTTL(capacidade_maxima=2)

        # 1. Miss inicial
        assert await cache.obter("chave1") is None

        # 2. Armazena com TTL válido
        await cache.definir("chave1", "valor1", ttl_segundos=10.0)
        assert await cache.obter("chave1") == "valor1"

        # 3. Item expirado (TTL negativo)
        await cache.definir("chave_expirada", "valor_expirado", ttl_segundos=-1.0)
        assert await cache.obter("chave_expirada") is None

        # 4. Despejo por capacidade máxima (capacidade 2)
        await cache.definir("chave2", "valor2", ttl_segundos=60.0)
        await cache.definir("chave3", "valor3", ttl_segundos=120.0)

        stats = await cache.estatisticas()
        assert stats["capacidade_maxima"] == 2
        assert stats["tamanho_atual"] <= 2
        assert stats["hits"] >= 1
        assert stats["misses"] >= 2
        assert "taxa_acerto_pct" in stats

    asyncio.run(_fluxo_teste())


def test_otimizacao_apis_cache_geocoding_e_metricas_telemetria():
    """Valida que chamadas repetidas utilizam cache de alta performance e refletem na telemetria."""
    import asyncio

    from app.core.cache import CACHE_SISTEMA
    from app.services.clima_service import buscar_coordenadas_async

    async def _testar_geocoding_cache():
        # Limpa cache antes do teste
        await CACHE_SISTEMA.limpar()

        import httpx

        async with httpx.AsyncClient() as c:
            # Primeira chamada: executa busca e alimenta cache (miss)
            res1 = await buscar_coordenadas_async(c, "Teresina", "PI")
            assert res1[0] != 0.0

            # Segunda chamada com os mesmos argumentos: recupera imediatamente do cache (hit)
            res2 = await buscar_coordenadas_async(c, "Teresina", "PI")
            assert res1 == res2

            stats = await CACHE_SISTEMA.estatisticas()
            assert stats["hits"] >= 1

    asyncio.run(_testar_geocoding_cache())

    # Valida que o endpoint de telemetria expõe os dados de cache
    resp_metricas = client.get("/api/v1/telemetria/metricas")
    assert resp_metricas.status_code == 200
    dados = resp_metricas.json()
    assert "cache" in dados
    assert "taxa_acerto_pct" in dados["cache"]
    assert "hits" in dados["cache"]
    assert "misses" in dados["cache"]


def test_circuit_breaker_transicoes_e_fallback_imediato():
    """Valida o ciclo de vida completo do Circuit Breaker: CLOSED -> OPEN -> HALF_OPEN -> CLOSED."""
    import asyncio

    from app.core.circuit_breaker import CircuitBreaker, CircuitState

    async def _testar_cb():
        cb = CircuitBreaker("TesteUnitario", falhas_limite=2, tempo_recuperacao_segundos=0.3)
        assert cb.estado == CircuitState.CLOSED

        async def _chamada_falha():
            raise TimeoutError("Conexão remota expirada")

        def _fallback():
            return "resultado_fallback"

        # 1ª falha: continua CLOSED
        res1 = await cb.executar(_chamada_falha, fallback_func=_fallback)
        assert res1 == "resultado_fallback"
        assert cb.estado == CircuitState.CLOSED

        # 2ª falha consecutiva: atinge falhas_limite e abre o circuito (OPEN)
        res2 = await cb.executar(_chamada_falha, fallback_func=_fallback)
        assert res2 == "resultado_fallback"
        assert cb.estado == CircuitState.OPEN

        # 3ª chamada: circuito aberto deve acionar fallback imediatamente sem chamar a função remota
        chamou_remoto = False

        async def _chamada_nao_deve_ocorrer():
            nonlocal chamou_remoto
            chamou_remoto = True
            return "remoto"

        res3 = await cb.executar(_chamada_nao_deve_ocorrer, fallback_func=_fallback)
        assert res3 == "resultado_fallback"
        assert chamou_remoto is False
        assert cb.obter_metricas()["total_rejeicoes"] >= 1

        # Aguarda a janela de resfriamento (0.3s)
        await asyncio.sleep(0.4)
        assert cb.estado == CircuitState.HALF_OPEN

        # Chamada bem-sucedida em HALF_OPEN recupera o circuito para CLOSED
        async def _chamada_sucesso():
            return "sucesso_remoto"

        res4 = await cb.executar(_chamada_sucesso, fallback_func=_fallback)
        assert res4 == "sucesso_remoto"
        assert cb.estado == CircuitState.CLOSED
        assert cb.obter_metricas()["falhas_consecutivas"] == 0

    asyncio.run(_testar_cb())


def test_circuit_breaker_osrm_e_degradacao_graciosa():
    """Valida que quando o circuito OSRM está aberto, o sistema degrada imediatamente para rota geodésica."""
    from app.core.circuit_breaker import CIRCUIT_BREAKER_OSRM

    try:
        CIRCUIT_BREAKER_OSRM.forcar_abertura()
        payload = {
            "origem_cidade": "Teresina",
            "origem_uf": "PI",
            "destino_cidade": "Parnaíba",
            "destino_uf": "PI",
        }
        resposta = client.post("/api/v1/roteiros/planejar", json=payload)
        assert resposta.status_code == 200
        dados = resposta.json()
        assert dados["percurso"]["provedor"] == "estimativa_geodesica"
        assert dados["percurso"]["distancia_km"] > 0
        assert len(dados["percurso"]["geometria"]) > 0
    finally:
        CIRCUIT_BREAKER_OSRM.reset()


def test_circuit_breaker_clima_aberto_degradacao_graciosa():
    """Valida retorno defensivo imediato do serviço de clima quando circuito está aberto."""
    import asyncio

    import httpx
    from app.core.circuit_breaker import CIRCUIT_BREAKER_CLIMA
    from app.services.clima_service import obter_clima_async

    async def _testar():
        try:
            CIRCUIT_BREAKER_CLIMA.forcar_abertura()
            async with httpx.AsyncClient() as c:
                res = await obter_clima_async(c, -5.0919, -42.8034)
                assert res["status"] in ("erro_timeout", "sucesso")
                assert "temperatura" in res
        finally:
            CIRCUIT_BREAKER_CLIMA.reset()

    asyncio.run(_testar())


def test_retry_assincrono_backoff():
    """Valida o funcionamento do utilitário de retry assíncrono com tolerância a falhas transitórias."""
    import asyncio

    import httpx
    from app.core.circuit_breaker import executar_com_retry_async

    async def _testar_retry():
        tentativas = 0

        async def _operacao_flaky():
            nonlocal tentativas
            tentativas += 1
            if tentativas < 2:
                raise httpx.ConnectTimeout("Falha transitória na conexão")
            return "operacao_concluida"

        res = await executar_com_retry_async(
            _operacao_flaky, max_tentativas=3, delay_inicial=0.05, backoff_fator=1.5
        )
        assert res == "operacao_concluida"
        assert tentativas == 2

    asyncio.run(_testar_retry())


def test_handler_global_erro_500_sem_vazamento_cwe209():
    """Valida que erros internos 500 retornam JSON higienizado com código de rastreio sem vazar traceback (CWE-209)."""

    # Adiciona rota temporária que lança exceção deliberada
    @app.get("/api/v1/teste-erro-interno-sensivel", include_in_schema=False)
    async def _rota_falha():
        raise RuntimeError(
            "Falha crítica no PostgreSQL: user='admin' pass='secret_123' at /app/secret.py:42"
        )

    cliente_local = TestClient(app, raise_server_exceptions=False)
    resposta = cliente_local.get("/api/v1/teste-erro-interno-sensivel")
    assert resposta.status_code == 500
    dados = resposta.json()
    assert dados["tipo"] == "InternalServerError"
    assert "codigo_rastreio" in dados
    assert dados["detail"] == "Ocorreu um erro interno no servidor ao processar a requisição."
    # Garantia inegociável de segurança CWE-209: não expõe detalhes internos
    assert "secret_123" not in resposta.text
    assert "secret.py" not in resposta.text
    assert "Traceback" not in resposta.text


def test_endpoint_circuit_breakers_telemetria():
    """Valida que o endpoint de telemetria expõe a saúde e estado de todos os Circuit Breakers."""
    resposta = client.get("/api/v1/telemetria/circuit-breakers")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["status"] == "operacional"
    assert "circuit_breakers" in dados
    cbs = dados["circuit_breakers"]
    assert "osrm" in cbs
    assert "clima" in cbs
    assert "geocoding" in cbs
    assert cbs["osrm"]["estado"] in ("CLOSED", "OPEN", "HALF_OPEN")


def test_idempotencia_concorrente_conflito_409():
    """Valida bloqueio de cliques concorrentes com HTTP 409 Conflict em /mapa-rota e /planejar."""
    from app.routers.roteiros import REQUISICOES_ATIVAS

    chave_teste_mapa = "mapa:teresina_pi->parnaíba_pi:combustao"
    chave_teste_planejar = "visitante-demo:teresina_pi->parnaíba_pi"

    # Simula requisição concorrente ativa para /mapa-rota
    REQUISICOES_ATIVAS.add(chave_teste_mapa)
    try:
        resp = client.post(
            "/api/v1/roteiros/mapa-rota",
            json={
                "origem_cidade": "Teresina",
                "origem_uf": "PI",
                "destino_cidade": "Parnaíba",
                "destino_uf": "PI",
                "tipo_veiculo": "combustao",
            },
        )
        assert resp.status_code == 409
        assert "Já existe uma consulta de rota em andamento" in resp.json()["detail"]
    finally:
        REQUISICOES_ATIVAS.discard(chave_teste_mapa)

    # Simula requisição concorrente ativa para /planejar
    REQUISICOES_ATIVAS.add(chave_teste_planejar)
    try:
        resp2 = client.post(
            "/api/v1/roteiros/planejar",
            json={
                "origem_cidade": "Teresina",
                "origem_uf": "PI",
                "destino_cidade": "Parnaíba",
                "destino_uf": "PI",
            },
        )
        assert resp2.status_code == 409
        assert "Já existe uma requisição em andamento" in resp2.json()["detail"]
    finally:
        REQUISICOES_ATIVAS.discard(chave_teste_planejar)


def test_concorrencia_postos_e_carregadores_com_semaforo():
    """Valida que consultas a Overpass e OpenChargeMap executam concorrentemente com semáforos."""
    import asyncio

    import httpx
    from app.services.postos_service import _buscar_carregadores_ocm, _buscar_postos_overpass

    pontos_amostra = [
        (-5.0919, -42.8034),
        (-4.5000, -42.5000),
        (-3.0000, -41.7700),
    ]

    async def _testar_concorrencia():
        async with httpx.AsyncClient() as c:
            # Overpass concorrente
            postos = await _buscar_postos_overpass(c, pontos_amostra, "PI")
            assert isinstance(postos, list)

            # OCM concorrente
            carregadores = await _buscar_carregadores_ocm(c, pontos_amostra)
            assert isinstance(carregadores, list)

    asyncio.run(_testar_concorrencia())


def test_gemini_async_nativo_fallback_sem_bloqueio():
    """Valida que o serviço Gemini assíncrono nativo opera sem bloquear threads."""
    import asyncio

    from app.services.gemini_service import _executar_gemini_async, gerar_guia_ia_async

    async def _testar_ia():
        # Quando chave está ausente ou ambiente de teste
        texto = await _executar_gemini_async("Teste de prompt")
        # Deve retornar None ou string sem lançar exceção não tratada
        assert texto is None or isinstance(texto, str)

        guia, diag = await gerar_guia_ia_async(
            destino="Parnaíba",
            dias_estadia=2,
            estilo_viagem="ecoturismo",
        )
        assert len(guia) > 50
        assert "parnaíba" in guia.lower()
        assert diag["status"] in ("sucesso", "aviso_fallback", "erro_ia")

    asyncio.run(_testar_ia())


def test_liveness_probe_healthz():
    """Valida o endpoint de liveness probe /healthz para orquestradores (K8s/Docker)."""
    resposta = client.get("/healthz")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["status"] == "healthy"
    assert dados["versao"] == "2.0.0"
    assert "timestamp" in dados


def test_readiness_probe_readyz():
    """Valida o endpoint de readiness probe /readyz com auditoria de subsistemas internos."""
    resposta = client.get("/readyz")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["status"] == "ready"
    assert "checks" in dados
    assert dados["checks"]["pool_http"] == "operacional"
    assert dados["checks"]["armazenamento"] == "operacional"
    assert dados["checks"]["circuit_breakers"] == "operacional"


def test_middleware_x_request_id_gerado_e_propagado():
    """Valida geração automática e propagação de Correlation ID (X-Request-ID) no ciclo HTTP."""
    # 1. Sem header prévio: API gera UUID automático
    resp1 = client.get("/")
    assert resp1.status_code == 200
    assert "X-Request-ID" in resp1.headers
    assert len(resp1.headers["X-Request-ID"]) >= 16
    assert "X-Process-Time" in resp1.headers

    # 2. Com header prévio: API preserva o Correlation ID do cliente para rastreabilidade
    cid_cliente = "cid-customizado-12345"
    resp2 = client.get("/", headers={"X-Request-ID": cid_cliente})
    assert resp2.status_code == 200
    assert resp2.headers["X-Request-ID"] == cid_cliente


def test_prometheus_metrics_endpoint():
    """Valida que /metrics expõe métricas no formato padrão OpenMetrics/Prometheus."""
    # Testa na raiz e na rota da telemetria
    for rota in ("/metrics", "/api/v1/telemetria/metrics"):
        resposta = client.get(rota)
        assert resposta.status_code == 200
        assert "text/plain" in resposta.headers["content-type"]
        texto = resposta.text
        assert "turista_uptime_seconds" in texto
        assert "turista_http_requests_total" in texto
        assert "turista_circuit_breaker_state" in texto
        assert "turista_cache_hits_total" in texto


def test_logging_estruturado_e_ausencia_prints():
    """Valida que o formatador de log estruturado gera JSON válido com correlation_id."""
    import json
    import logging

    from app.core.logging_config import StructuredJsonFormatter, definir_correlation_id

    formatter = StructuredJsonFormatter()
    definir_correlation_id("test-corr-id-999")

    record = logging.LogRecord(
        name="app.test",
        level=logging.WARNING,
        pathname="test.py",
        lineno=10,
        msg="Teste de log estruturado",
        args=(),
        exc_info=None,
    )
    record.correlation_id = "test-corr-id-999"

    saida_json = formatter.format(record)
    dados = json.loads(saida_json)
    assert dados["level"] == "WARNING"
    assert dados["logger"] == "app.test"
    assert dados["message"] == "Teste de log estruturado"
    assert dados["correlation_id"] == "test-corr-id-999"
    assert "timestamp" in dados


def test_catalogo_destinos_modularizado():
    """Valida o isolamento de responsabilidade (SRP) do catálogo de destinos em app.core.catalogo."""
    import app.routers.roteiros as roteiros_mod
    from app.core.catalogo import CATALOGO_DESTINOS, obter_dados_destino_curado

    assert hasattr(roteiros_mod, "obter_dados_destino_curado")
    assert "Parnaíba" in CATALOGO_DESTINOS
    assert "Teresina" in CATALOGO_DESTINOS

    # Busca com acentuação e case-insensitive
    curado_parnaiba = obter_dados_destino_curado("Parnaíba")
    assert curado_parnaiba is not None
    assert curado_parnaiba["nome"] == "Parnaíba"
    assert len(curado_parnaiba["atrativos"]) > 0

    # Novos destinos curados no Brasil
    curado_salvador = obter_dados_destino_curado("Salvador")
    assert curado_salvador is not None
    assert any("Pelourinho" in a for a in curado_salvador["atrativos"])
    assert any("Acarajé" in g or "Casa de Tereza" in g for g in curado_salvador["gastronomia"])

    # Destino desconhecido retorna None sem exceção
    assert obter_dados_destino_curado("Destino Inexistente No Mundo") is None


def test_anti_alucinacao_guia_e_fallback():
    """Valida que o fallback de destinos desconhecidos e o prompt da IA não criam marcas fictícias."""
    from app.core.catalogo import gerar_fallback_destino
    from app.services.gemini_service import montar_prompt_guia

    descricao, atrativos, gastronomia = gerar_fallback_destino("Cidade Desconhecida")
    # Não pode conter nomes de marcas/restaurantes fictícios inventados
    todos_itens = " ".join(atrativos + gastronomia).lower()
    assert "sabor da terra" not in todos_itens
    assert "doceria e sorveteria tropical" not in todos_itens
    assert "pizzaria forno a lenha" not in todos_itens

    # Prompt do Gemini deve conter diretriz explícita de veracidade factual
    prompt = montar_prompt_guia(
        destino="Salvador",
        atrativos=atrativos,
        gastronomia=gastronomia,
    )
    assert "VERACIDADE FACTUAL E SALVAGUARDA ANTI-ALUCINAÇÃO" in prompt


def test_estimativa_custos_negocio_combustao_e_eletrico():
    """Valida a lógica de negócio dos custos operacionais focando exclusivamente no consumo energético."""
    from app.services.custos_service import calcular_estimativa_custos

    # 1. Integração com calcular_estimativa_custos (combustão): validação do custo total baseado no combustível
    custos_combustao = calcular_estimativa_custos(
        distancia_km=500.0,
        tipo_veiculo="combustao",
        consumo_km_l=10.0,
        preco_litro=5.0,
        origem_uf="SP",
        destino_uf="PR",
    )
    assert custos_combustao["custo_combustivel"] == 250.0
    assert custos_combustao["custo_total_estimado"] == 250.0

    # 2. No modo elétrico o custo total deve refletir a energia consumida
    custos_eletrico = calcular_estimativa_custos(
        distancia_km=500.0,
        tipo_veiculo="eletrico",
        consumo_km_kwh=5.0,
        preco_kwh=1.0,
        origem_uf="SP",
        destino_uf="PR",
    )
    assert custos_eletrico["custo_energia"] == 100.0
    assert custos_eletrico["custo_total_estimado"] == 100.0


def test_bloqueio_processo_e_thread_storage(tmp_path):
    """Valida a aquisição e liberação segura do contexto de bloqueio multi-processo e multi-thread."""
    from app.services.storage_service import _bloqueio_processo_e_thread

    arquivo_teste = tmp_path / "arquivo_teste.json"
    arquivo_teste.write_text("{}", encoding="utf-8")

    # Garante que o context manager entra e sai sem deadlocks ou falhas
    with _bloqueio_processo_e_thread(arquivo_teste):
        arquivo_teste.write_text('{"status": "bloqueado"}', encoding="utf-8")

    assert "bloqueado" in arquivo_teste.read_text(encoding="utf-8")


def test_geracao_servico_gpx_valido():
    """Valida a estrutura XML e tags essenciais geradas pelo gpx_service para dispositivos GPS."""
    import xml.etree.ElementTree as ET

    from app.services.gpx_service import gerar_xml_gpx

    geometria_amostra = [
        [-5.0919, -42.8034],
        [-4.5000, -42.5000],
        [-2.9090, -41.7770],
    ]
    altitudes_amostra = [72.0, 150.0, 5.0]
    paradas_amostra = [
        {
            "nome": "Posto Rota Norte",
            "lat": -4.5000,
            "lon": -42.5000,
            "bandeira": "Ipiranga",
            "km_na_rota": 120.0,
            "tipo": "combustivel",
        }
    ]

    xml_str = gerar_xml_gpx(
        origem="Teresina",
        destino="Parnaíba",
        geometria=geometria_amostra,
        paradas=paradas_amostra,
        altitudes=altitudes_amostra,
        distancia_km=340.0,
    )

    assert (
        "<?xml version='1.0' encoding='utf-8'?>" in xml_str
        or '<?xml version="1.0" encoding="utf-8"?>' in xml_str
    )
    assert "<gpx" in xml_str
    assert "Teresina para Parnaíba" in xml_str
    assert "<wpt" in xml_str
    assert "<trk>" in xml_str
    assert "<trkseg>" in xml_str
    assert "<trkpt" in xml_str
    assert "<ele>72.0</ele>" in xml_str

    # Validação de parse XML estrito
    root = ET.fromstring(xml_str)
    assert "gpx" in root.tag


def test_endpoint_exportar_gpx_post():
    """Valida o endpoint POST /api/v1/roteiros/exportar/gpx e cabeçalhos de download para GPS."""
    payload = {
        "origem": "Teresina",
        "destino": "Parnaíba",
        "geometria": [
            [-5.0919, -42.8034],
            [-2.9090, -41.7770],
        ],
        "distancia_km": 340.0,
        "altitudes": [72.0, 5.0],
    }
    resposta = client.post("/api/v1/roteiros/exportar/gpx", json=payload)
    assert resposta.status_code == 200
    assert "application/gpx+xml" in resposta.headers["content-type"]
    assert "attachment; filename=" in resposta.headers["content-disposition"]
    assert "roteiro_teresina_para_parnaiba.gpx" in resposta.headers["content-disposition"]
    assert "<gpx" in resposta.text
    assert "<trkpt" in resposta.text


def test_mapa_rota_com_altimetria_e_custos():
    """Valida que o endpoint /mapa-rota retorna altimetria completa e custos operacionais."""
    payload = {
        "origem_cidade": "Teresina",
        "origem_uf": "PI",
        "destino_cidade": "Parnaíba",
        "destino_uf": "PI",
        "tipo_veiculo": "combustao",
    }
    resposta = client.post("/api/v1/roteiros/mapa-rota", json=payload)
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["status"] == "sucesso"
    assert "altimetria" in dados
    assert "ganho_elevacao_m" in dados["altimetria"]
    assert "custos_estimados" in dados
    assert dados["custos_estimados"]["custo_total_estimado"] > 0


def test_calculo_esg_sustentabilidade_combustao_e_eletrico():
    """Valida o cálculo de pegada de carbono (CO2), emissões evitadas e neutralização florestal."""
    from app.services.custos_service import calcular_indicadores_esg

    # Combustão Gasolina (340 km / 12 km/l = ~28.33 L * 2.28 kg/L = ~64.6 kg CO2)
    esg_comb = calcular_indicadores_esg(
        distancia_km=340.0,
        tipo_veiculo="combustao",
        tipo_combustivel="gasolina",
        quantidade_energia=28.33,
    )
    assert esg_comb["emissao_co2_kg"] > 50.0
    assert esg_comb["arvores_compensacao"] > 2.0
    assert "kg de CO₂" in esg_comb["descricao_esg"]

    # Elétrico (340 km / 6.5 km/kWh = ~52.3 kWh * 0.085 kg/kWh = ~4.4 kg CO2)
    esg_ev = calcular_indicadores_esg(
        distancia_km=340.0,
        tipo_veiculo="eletrico",
        tipo_combustivel="eletricidade",
        quantidade_energia=52.3,
    )
    assert esg_ev["emissao_co2_kg"] < 10.0
    assert esg_ev["emissao_evitada_kg"] > 50.0
    assert "Excelente" in esg_ev["classificacao_esg"]


def test_calculo_rateio_passageiros_divisao_correta():
    """Valida a divisão equitativa de despesas entre passageiros e mensagem pronta para WhatsApp/Pix."""
    from app.services.custos_service import calcular_rateio_viagem

    rateio_1 = calcular_rateio_viagem(custo_total=200.0, num_passageiros=1, origem="A", destino="B")
    assert rateio_1["cota_por_passageiro"] == 200.0
    assert rateio_1["num_passageiros"] == 1

    rateio_4 = calcular_rateio_viagem(custo_total=200.0, num_passageiros=4, origem="A", destino="B")
    assert rateio_4["cota_por_passageiro"] == 50.0
    assert rateio_4["num_passageiros"] == 4
    assert "R$ 50.00" in rateio_4["mensagem_compartilhamento"]
    assert "Rateio da Viagem" in rateio_4["mensagem_compartilhamento"]


def test_endpoints_mapa_rota_e_custos_com_esg_e_rateio():
    """Valida que /mapa-rota e /calcular-custos retornam indicadores ESG e rateio de despesas estruturados."""
    # 1. Teste em /calcular-custos
    payload_custos = {
        "distancia_km": 300.0,
        "tipo_veiculo": "combustao",
        "consumo_km_l": 10.0,
        "preco_litro": 6.00,
        "num_passageiros": 3,
        "cidade_origem": "Teresina",
        "cidade_destino": "Parnaíba",
    }
    res_c = client.post("/api/v1/roteiros/custos", json=payload_custos)
    assert res_c.status_code == 200
    dados_c = res_c.json()
    assert "esg" in dados_c and dados_c["esg"] is not None
    assert dados_c["esg"]["emissao_co2_kg"] > 0
    assert "rateio" in dados_c and dados_c["rateio"] is not None
    assert dados_c["rateio"]["num_passageiros"] == 3
    # 300 km / 10 = 30L * 6.0 = R$ 180 / 3 = R$ 60
    assert dados_c["rateio"]["cota_por_passageiro"] == 60.0

    # 2. Teste em /mapa-rota
    payload_mapa = {
        "origem_cidade": "Teresina",
        "origem_uf": "PI",
        "destino_cidade": "Parnaíba",
        "destino_uf": "PI",
        "tipo_veiculo": "eletrico",
        "num_passageiros": 2,
    }
    res_m = client.post("/api/v1/roteiros/mapa-rota", json=payload_mapa)
    assert res_m.status_code == 200
    dados_m = res_m.json()
    custos_m = dados_m["custos_estimados"]
    assert "esg" in custos_m
    assert custos_m["esg"]["emissao_evitada_kg"] > 0
    assert "rateio" in custos_m
    assert custos_m["rateio"]["num_passageiros"] == 2


def test_altimetria_extremos_com_pontos_intermediarios():
    """Garante que a altitude mínima e máxima consideram picos e vales intermediários e não só origem e destino."""
    from app.services.custos_service import calcular_estimativa_custos

    # Origem a 50m, destino a 150m, mas com vale a 20m e pico de serra a 800m
    pontos = [50.0, 20.0, 300.0, 800.0, 450.0, 150.0]
    resultado = calcular_estimativa_custos(
        distancia_km=180.0,
        tipo_veiculo="combustao",
        consumo_km_l=12.0,
        preco_litro=5.80,
        altitude_origem_m=50.0,
        altitude_destino_m=150.0,
        perfil_relevo="ondulado",
        impacto_consumo_pct=5.0,
        pontos_altimetria=pontos,
    )
    alt = resultado["altimetria"]
    assert alt["altitude_minima_m"] == 20.0
    assert alt["altitude_maxima_m"] == 800.0
    assert alt["pontos_altimetria"] == pontos


def test_telemetria_isolamento_sessoes_sem_vazamento():
    """Garante que a telemetria não vaza a sessão ativa de outro usuário ao alternar para visitante."""
    import time

    from app.routers.telemetria import ESTATISTICAS_SISTEMA

    # Registra sessão de usuário Google
    ESTATISTICAS_SISTEMA["sessoes_ativas"]["google-Instrutor-teste"] = {
        "user_id": "google-Instrutor-teste",
        "user_nome": "Instrutor Exemplo",
        "modo_auth": "google",
        "tempo_inicio": time.time() - 3600,
        "tempo_total_sessao_segundos": 3600,
        "atualizado_em": time.time(),
    }
    ESTATISTICAS_SISTEMA["ultima_requisicao"] = {
        "rota": "Teresina ➔ Fortaleza",
        "tempo_total_ms": 1500,
        "user_id": "google-Instrutor-teste",
    }

    # Novo visitante faz consulta de métricas
    resp = client.get(
        "/api/v1/telemetria/metricas", headers={"x-user-id": "visitante-novo-sem-sessao"}
    )
    assert resp.status_code == 200
    dados = resp.json()

    # Não deve vazar a sessão de Instrutor como sessao_usuario
    assert dados["sessao_usuario"] is None
    # Não deve vazar a última requisição de Instrutor
    assert dados["ultima_requisicao"] is None

    resp_Instrutor = client.get(
        "/api/v1/telemetria/metricas", headers={"x-user-id": "google-Instrutor-teste"}
    )
    assert resp_Instrutor.status_code == 200
    dados_Instrutor = resp_Instrutor.json()
    assert dados_Instrutor["sessao_usuario"]["user_id"] == "google-Instrutor-teste"
    assert dados_Instrutor["ultima_requisicao"]["user_id"] == "google-Instrutor-teste"


def test_preferencia_rota_mais_rapida_vs_mais_economica_mapa_rota():
    """Valida que o endpoint /mapa-rota processa e retorna as opções de rota mais rápida e mais econômica."""
    # 1. Rota mais rápida
    resp_rapida = client.post(
        "/api/v1/roteiros/mapa-rota",
        json={
            "origem_cidade": "Piripiri",
            "origem_uf": "PI",
            "destino_cidade": "Ubajara",
            "destino_uf": "CE",
            "tipo_veiculo": "combustao",
            "preferencia_rota": "mais_rapida",
        },
    )
    assert resp_rapida.status_code == 200
    dados_rapida = resp_rapida.json()
    assert dados_rapida["preferencia_rota"] == "mais_rapida"
    assert "criterio_aplicado" in dados_rapida
    assert dados_rapida["total_rotas_encontradas"] >= 1
    assert isinstance(dados_rapida["rotas_alternativas"], list)
    assert len(dados_rapida["rotas_alternativas"]) >= 1
    assert isinstance(dados_rapida["resumo_comparativo"], str)

    # 2. Rota mais econômica
    resp_eco = client.post(
        "/api/v1/roteiros/mapa-rota",
        json={
            "origem_cidade": "Piripiri",
            "origem_uf": "PI",
            "destino_cidade": "Ubajara",
            "destino_uf": "CE",
            "tipo_veiculo": "combustao",
            "preferencia_rota": "mais_economica",
        },
    )
    assert resp_eco.status_code == 200
    dados_eco = resp_eco.json()
    assert dados_eco["preferencia_rota"] == "mais_economica"
    assert "criterio_aplicado" in dados_eco
    assert dados_eco["total_rotas_encontradas"] >= 1
    assert isinstance(dados_eco["rotas_alternativas"], list)
    assert isinstance(dados_eco["resumo_comparativo"], str)


def test_preferencia_rota_planejar_roteiro():
    """Valida que o endpoint /planejar aceita preferencia_rota e retorna percurso com rotas alternativas."""
    from unittest.mock import AsyncMock, patch

    mock_gemini = AsyncMock(return_value="Roteiro com IA e foco em sustentabilidade")
    with patch("app.services.gemini_service.gerar_guia_ia_async", mock_gemini):
        resp = client.post(
            "/api/v1/roteiros/planejar",
            json={
                "origem_cidade": "Piripiri",
                "origem_uf": "PI",
                "destino_cidade": "Ubajara",
                "destino_uf": "CE",
                "dias_estadia": 1,
                "preferencia_rota": "mais_economica",
            },
        )
        assert resp.status_code == 200
        dados = resp.json()
        assert "percurso" in dados
        percurso = dados["percurso"]
        assert percurso["preferencia_rota"] == "mais_economica"
        assert "criterio_aplicado" in percurso
        assert isinstance(percurso["rotas_alternativas"], list)
        assert isinstance(percurso["resumo_comparativo"], str)


def test_analisador_estradas_federais_vs_estaduais():
    """Valida que o analisador identifica corretamente rodovias federais (BRs) e estaduais."""
    from app.services.rota_service import _analisar_estradas_rota

    rota_mock = {
        "distance": 100000.0,
        "legs": [
            {
                "steps": [
                    {"distance": 10000.0, "name": "Avenida Brasil", "ref": ""},
                    {"distance": 60000.0, "name": "Rodovia Presidente Dutra", "ref": "BR-116"},
                    {"distance": 30000.0, "name": "Rodovia dos Imigrantes", "ref": "SP-160"},
                ]
            }
        ],
    }
    analise = _analisar_estradas_rota(rota_mock)
    assert analise["km_total"] == 100.0
    assert analise["km_federal"] == 60.0
    assert analise["pct_federal"] == 60.0
    assert analise["km_estadual"] == 30.0
    assert analise["pct_estadual"] == 30.0
    assert analise["km_local"] == 10.0
    assert "BR-116" in analise["principais_federais"]
    assert "SP-160" in analise["principais_estaduais"]


def test_selecao_rota_unica_sem_duplicata_quando_inexiste_alternativa():
    """Valida que quando inexiste rota alternativa viável, apenas 1 opção é sugerida (sem duplicata)."""
    resp = client.post(
        "/api/v1/roteiros/mapa-rota",
        json={
            "origem_cidade": "Piripiri",
            "origem_uf": "PI",
            "destino_cidade": "Ubajara",
            "destino_uf": "CE",
            "preferencia_rota": "custo_beneficio",
        },
    )
    assert resp.status_code == 200
    dados = resp.json()
    assert dados["total_rotas_encontradas"] == 1
    assert len(dados["rotas_alternativas"]) == 1
    rota_unica = dados["rotas_alternativas"][0]
    assert rota_unica["titulo"] == "Sugestão 01"
    assert rota_unica["selecionada"] is True


def test_selecao_rotas_alternativas_federais_e_custo_beneficio_distintas():
    """Valida que quando há múltiplas rotas, são nomeadas Sugestão 01 e Sugestão 02."""
    from unittest.mock import AsyncMock, patch

    mock_rota = {
        "distancia": "77.5 km",
        "distancia_km": 77.5,
        "duracao": "1h 17min",
        "duracao_segundos": 4620,
        "passos": ["Siga pela BR-050"],
        "geometria": [[-23.55, -46.63], [-23.96, -46.33]],
        "rota_ecologica_disponivel": True,
        "consumo_combustivel_ml": None,
        "consumo_combustivel_l": None,
        "co2_estimado_kg": None,
        "economia_eco_vs_rapida": None,
        "preferencia_rota": "rodovias_federais",
        "criterio_aplicado": "rodovias_federais",
        "total_rotas_encontradas": 2,
        "rotas_alternativas": [
            {
                "tipo": "custo_beneficio",
                "titulo": "Sugestão 01",
                "distancia": "77.5 km",
                "distancia_km": 77.5,
                "duracao": "1h 17min",
                "duracao_segundos": 4620,
                "pct_federal": 0.0,
                "km_federal": 0.0,
                "detalhes_estradas": "Menor tempo e despesas de viagem",
                "selecionada": False,
            },
            {
                "tipo": "rodovias_federais",
                "titulo": "Sugestão 02",
                "distancia": "73.3 km",
                "distancia_km": 73.3,
                "duracao": "1h 18min",
                "duracao_segundos": 4680,
                "pct_federal": 88.0,
                "km_federal": 64.5,
                "detalhes_estradas": "88.0% em BRs (64.5 km)",
                "selecionada": True,
            },
        ],
        "resumo_comparativo": "Sugestão 02 selecionada: 88.0% em BRs.",
        "status": "sucesso",
    }
    with patch("app.routers.roteiros.calcular_rota_osrm_async", AsyncMock(return_value=mock_rota)):
        resp = client.post(
            "/api/v1/roteiros/mapa-rota",
            json={
                "origem_cidade": "Piripiri",
                "origem_uf": "PI",
                "destino_cidade": "Ubajara",
                "destino_uf": "CE",
                "preferencia_rota": "rodovias_federais",
            },
        )
        assert resp.status_code == 200
        dados = resp.json()
        assert dados["total_rotas_encontradas"] == 2
        assert len(dados["rotas_alternativas"]) == 2
        titulos = [r["titulo"] for r in dados["rotas_alternativas"]]
        assert "Sugestão 01" in titulos
        assert "Sugestão 02" in titulos
        rota_sug02 = next(r for r in dados["rotas_alternativas"] if r["titulo"] == "Sugestão 02")
        assert rota_sug02["selecionada"] is True
        assert rota_sug02["pct_federal"] > 0


@pytest.mark.anyio
async def test_calcular_via_osrm_diferenciacao_e_unicidade():
    """Valida a lógica interna de _calcular_via_osrm garantindo que rotas sem alternativa retornam exatamente 1 rota."""
    import httpx
    from app.services.rota_service import _calcular_via_osrm

    async with httpx.AsyncClient() as http_client:
        res = await _calcular_via_osrm(http_client, -4.2711, -41.7769, -3.8558, -40.9236)
        assert res["status"] == "sucesso"
        assert res["total_rotas_encontradas"] == 1
        assert len(res["rotas_alternativas"]) == 1
        assert res["rotas_alternativas"][0]["titulo"] == "Sugestão 01"
        assert res["rotas_alternativas"][0]["selecionada"] is True
        assert "geometria" in res["rotas_alternativas"][0]
        assert isinstance(res["rotas_alternativas"][0]["geometria"], list)


@pytest.mark.anyio
async def test_calcular_via_osrm_vantagem_federal_real():
    """Garante que a Sugestão 01 seja preservada se a rota candidata não tiver vantagem em rodovias federais."""
    from unittest.mock import AsyncMock

    import httpx
    from app.services.rota_service import _calcular_via_osrm

    # Mock OSRM retornando rota 1 com 80km federal e rota 2 com 10km federal (pior em BRs)
    mock_routes = [
        {
            "distance": 100000.0,
            "duration": 3600.0,
            "geometry": "_p~iF~ps|U_ulLnnqC_mqNvxq`@",
            "legs": [
                {
                    "steps": [
                        {"maneuver": {"type": "depart"}, "name": "BR-116", "distance": 80000.0},
                        {"maneuver": {"type": "arrive"}, "name": "Via local", "distance": 20000.0},
                    ]
                }
            ],
        },
        {
            "distance": 115000.0,
            "duration": 4200.0,
            "geometry": "_p~iF~ps|U_ulLnnqC_mqNvxq`@",
            "legs": [
                {
                    "steps": [
                        {"maneuver": {"type": "depart"}, "name": "BR-101", "distance": 10000.0},
                        {"maneuver": {"type": "arrive"}, "name": "Via local", "distance": 105000.0},
                    ]
                }
            ],
        },
    ]

    from unittest.mock import MagicMock

    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"routes": mock_routes}

    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.return_value = mock_resp

    # Com preferencia_rota="rodovias_federais", a rota 1 tem 80km e a rota 2 tem 10km.
    # Não deve escolher a rota 2 como principal porque ela é pior em federais.
    res = await _calcular_via_osrm(
        mock_client, -23.55, -46.63, -22.90, -43.17, preferencia_rota="rodovias_federais"
    )
    assert res["status"] == "sucesso"
    assert res["total_rotas_encontradas"] == 2
    # Rota 01 deve permanecer selecionada por ter maior trecho federal (80 km vs 10 km)
    assert res["rotas_alternativas"][0]["selecionada"] is True
    assert res["rotas_alternativas"][1]["selecionada"] is False
