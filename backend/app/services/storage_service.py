"""Serviço de Persistência em JSON e em Memória (Thread-safe, Process-safe e Atômico)."""

import asyncio
import json
import logging
import os
import shutil
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import DATA_DIR, PONTOS_FILE, VIAGENS_FILE

try:
    import fcntl
except ImportError:
    fcntl = None  # Fallback defensivo para ambientes sem suporte a fcntl (ex: Windows)

logger = logging.getLogger("app.storage")

# Tempo de vida útil dos dados temporários de visitante: 2 horas (7.200 segundos)
TTL_VISITANTE_SEGUNDOS = 7200.0

lock_viagens = threading.RLock()
lock_pontos = threading.RLock()


def inicializar_diretorios() -> None:
    """Garante a existência do diretório de armazenamento de dados."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)


@contextmanager
def _bloqueio_processo_e_thread(caminho: Path):
    """Garante exclusão mútua simultânea entre threads (RLock) e processos (fcntl.flock)."""
    inicializar_diretorios()
    lock_obj = lock_pontos if "pontos" in caminho.name else lock_viagens
    with lock_obj:
        if fcntl is None:
            yield
            return

        lock_path = caminho.with_suffix(".lock")
        try:
            with open(lock_path, "a") as lock_file:
                try:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                    yield
                finally:
                    try:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                    except OSError:
                        pass
        except OSError as exc:
            logger.debug("Falha defensiva ao aplicar flock para %s: %s", lock_path, exc)
            yield


def _bloqueio_viagens():
    return _bloqueio_processo_e_thread(VIAGENS_FILE)


def _bloqueio_pontos():
    return _bloqueio_processo_e_thread(PONTOS_FILE)


def _gravar_json_atomico(caminho: Path, dados: Any) -> None:
    """Grava dados JSON de forma atômica no sistema de arquivos.

    Garante integridade contra corrupção mesmo em caso de falha de energia,
    interrupção de processo ou concorrência. Utiliza um arquivo temporário
    no mesmo diretório físico, seguido de flush/fsync e renomeação atômica (os.replace).
    """
    inicializar_diretorios()
    diretorio = caminho.parent
    arquivo_temporario = None

    try:
        # Cria arquivo temporário no mesmo diretório para garantir mesmo ponto de montagem (inode replace)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=diretorio,
            delete=False,
            prefix=f".{caminho.name}.",
            suffix=".tmp",
        ) as f_temp:
            arquivo_temporario = Path(f_temp.name)
            json.dump(dados, f_temp, ensure_ascii=False, indent=2)
            f_temp.flush()
            os.fsync(f_temp.fileno())

        # Mantém backup (.bak) do estado anterior consolidado se o arquivo de destino já existir
        if caminho.exists() and caminho.stat().st_size > 0:
            caminho_bak = caminho.with_suffix(".json.bak")
            try:
                shutil.copy2(caminho, caminho_bak)
            except Exception as exc:
                logger.warning("Falha ao gerar backup temporário em %s: %s", caminho_bak, exc)

        # Renomeação atômica garantida pelo kernel do SO
        os.replace(arquivo_temporario, caminho)
        arquivo_temporario = None
    except Exception as exc:
        logger.error("Erro crítico na gravação atômica em %s: %s", caminho, exc, exc_info=True)
        raise
    finally:
        # Limpeza defensiva caso tenha ocorrido exceção antes do os.replace
        if arquivo_temporario and arquivo_temporario.exists():
            try:
                arquivo_temporario.unlink()
            except Exception as exc:
                logger.debug(
                    "Falha defensiva na remoção do temporário %s: %s", arquivo_temporario, exc
                )


def _carregar_json_seguro(caminho: Path, valor_padrao: Any) -> Any:
    """Carrega dados JSON com tolerância a falhas e recuperação por backup em caso de corrupção."""
    inicializar_diretorios()
    if not caminho.exists() or caminho.stat().st_size == 0:
        return valor_padrao

    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as dec_err:
        logger.error(
            "Arquivo JSON corrompido detectado em %s: %s. Tentando recuperação por backup.",
            caminho,
            dec_err,
        )
        caminho_bak = caminho.with_suffix(".json.bak")
        if caminho_bak.exists() and caminho_bak.stat().st_size > 0:
            try:
                with open(caminho_bak, "r", encoding="utf-8") as f_bak:
                    dados_recuperados = json.load(f_bak)
                logger.info(
                    "Recuperação bem-sucedida a partir de %s para %s.", caminho_bak, caminho
                )
                _gravar_json_atomico(caminho, dados_recuperados)
                return dados_recuperados
            except Exception as bak_exc:
                logger.critical("Falha ao restaurar backup %s: %s", caminho_bak, bak_exc)

        # Quarentena do arquivo corrompido para não bloquear a inicialização da API
        quarentena = caminho.with_name(
            f"{caminho.name}.corrompido.{int(datetime.now().timestamp())}"
        )
        try:
            shutil.move(caminho, quarentena)
            logger.warning("Arquivo corrompido isolado em quarentena: %s", quarentena)
        except Exception as q_exc:
            logger.error(
                "Falha ao mover arquivo corrompido para quarentena %s: %s", quarentena, q_exc
            )

        return valor_padrao
    except Exception as exc:
        logger.error("Erro inesperado ao ler %s: %s", caminho, exc)
        return valor_padrao


def calcular_idade_roteiro_segundos(criado_em_str: str | None) -> float:
    """Calcula a idade de um roteiro em segundos a partir de sua data de criação ISO-8601."""
    if not criado_em_str:
        return 0.0
    try:
        s = str(criado_em_str).replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            return max(0.0, (datetime.now() - dt).total_seconds())
        return max(0.0, (datetime.now(dt.tzinfo) - dt).total_seconds())
    except Exception as exc:
        logger.debug("Falha na interpretação da data do roteiro '%s': %s", criado_em_str, exc)
        return 0.0


def carregar_pontos_json() -> dict[str, dict[str, Any]]:
    """Carrega os pontos turísticos cadastrados."""
    inicializar_diretorios()
    if not PONTOS_FILE.exists():
        # Dados iniciais semente
        semente = {
            "poty-1": {
                "id": "poty-1",
                "nome": "Canyon do Rio Poty",
                "cidade": "Castelo do Piauí",
                "estado": "PI",
                "categoria": "natural",
                "avaliacao": 4.9,
                "criado_em": "2026-03-29T08:00:00",
                "roteiro_ia_gerado": True,
            },
            "sete-cidades-2": {
                "id": "sete-cidades-2",
                "nome": "Parque Nacional de Sete Cidades",
                "cidade": "Piracuruca",
                "estado": "PI",
                "categoria": "natural",
                "avaliacao": 5.0,
                "criado_em": "2026-03-29T08:30:00",
                "roteiro_ia_gerado": True,
            },
            "capivara-3": {
                "id": "capivara-3",
                "nome": "Parque Nacional Serra da Capivara",
                "cidade": "São Raimundo Nonato",
                "estado": "PI",
                "categoria": "historico",
                "avaliacao": 5.0,
                "criado_em": "2026-03-29T09:00:00",
                "roteiro_ia_gerado": True,
            },
        }
        salvar_pontos_json(semente)
        return semente

    with _bloqueio_pontos():
        return _carregar_json_seguro(PONTOS_FILE, {})


def salvar_pontos_json(pontos: dict[str, dict[str, Any]]) -> None:
    """Salva os pontos turísticos no arquivo JSON de forma atômica."""
    with _bloqueio_pontos():
        try:
            _gravar_json_atomico(PONTOS_FILE, pontos)
        except Exception as exc:
            logger.error("Falha ao salvar pontos turísticos: %s", exc)


def carregar_viagens_usuario(user_id: str) -> list[dict[str, Any]]:
    """Carrega os roteiros de um usuário específico, aplicando expiração de 2h para visitantes."""
    with _bloqueio_viagens():
        dados = _carregar_json_seguro(VIAGENS_FILE, {})
        usuarios = dados.get("usuarios", {})
        user_data = usuarios.get(user_id, {})
        roteiros = user_data.get("roteiros", [])

        # Para usuários visitantes, filtra e expurga roteiros com mais de 2 horas (7200s)
        if user_id.startswith("visitante") and roteiros:
            roteiros_validos = [
                r
                for r in roteiros
                if calcular_idade_roteiro_segundos(r.get("criado_em")) <= TTL_VISITANTE_SEGUNDOS
            ]

            # Se houve expiração, reescreve o arquivo com os dados higienizados
            if len(roteiros_validos) != len(roteiros):
                user_data["roteiros"] = roteiros_validos
                try:
                    _gravar_json_atomico(VIAGENS_FILE, dados)
                except Exception as exc:
                    logger.warning(
                        "Falha ao persistir purga automática de visitante %s: %s", user_id, exc
                    )

            return roteiros_validos

        return roteiros


def contar_total_roteiros_sistema() -> int:
    """Retorna o total consolidado de roteiros persistidos por usuários logados no sistema (excluindo visitantes voláteis)."""
    with _bloqueio_viagens():
        dados = _carregar_json_seguro(VIAGENS_FILE, {})
        usuarios = dados.get("usuarios", {})
        return sum(
            len(u.get("roteiros", []))
            for uid, u in usuarios.items()
            if isinstance(u, dict)
            and "roteiros" in u
            and not str(uid).startswith("visitante")
            and not (isinstance(u.get("perfil"), dict) and u["perfil"].get("e_visitante") is True)
        )


def contar_total_roteiros_usuario(user_id: str) -> int:
    """Retorna a contagem de roteiros de um usuário específico."""
    viagens = carregar_viagens_usuario(user_id)
    return len(viagens)


def limpar_dados_visitante(user_id: str) -> bool:
    """Remove integralmente os dados e roteiros persistidos de um visitante específico."""
    with _bloqueio_viagens():
        dados = _carregar_json_seguro(VIAGENS_FILE, {})
        usuarios = dados.get("usuarios", {})
        if user_id in usuarios:
            del usuarios[user_id]
            try:
                _gravar_json_atomico(VIAGENS_FILE, dados)
                return True
            except Exception as exc:
                logger.error("Falha ao salvar dados após limpar visitante %s: %s", user_id, exc)
                return False
        return False


def limpar_todos_visitantes_expirados(
    max_idade_segundos: float = TTL_VISITANTE_SEGUNDOS,
) -> int:
    """Purga viagens e sessões de visitantes cuja data de criação exceda o tempo máximo de persistência."""
    purgados = 0
    with _bloqueio_viagens():
        dados = _carregar_json_seguro(VIAGENS_FILE, {})
        usuarios = dados.get("usuarios", {})
        chaves_visitantes = [uid for uid in usuarios if uid.startswith("visitante")]

        houve_alteracao = False
        for uid in chaves_visitantes:
            user_info = usuarios[uid]
            roteiros = user_info.get("roteiros", [])
            roteiros_validos = [
                r
                for r in roteiros
                if calcular_idade_roteiro_segundos(r.get("criado_em")) <= max_idade_segundos
            ]
            qtd_removida = len(roteiros) - len(roteiros_validos)
            if qtd_removida > 0:
                purgados += qtd_removida
                user_info["roteiros"] = roteiros_validos
                houve_alteracao = True

            # Se o visitante não tiver roteiros e for antigo, remove o registro
            if not roteiros_validos:
                del usuarios[uid]
                houve_alteracao = True

        if houve_alteracao:
            try:
                _gravar_json_atomico(VIAGENS_FILE, dados)
            except Exception as exc:
                logger.error("Falha ao persistir purga geral de visitantes: %s", exc)

        return purgados


def salvar_nova_viagem(
    user_id: str, roteiro: dict[str, Any], perfil: dict[str, Any] | None = None
) -> None:
    """Salva um novo roteiro para o usuário no JSON de forma atômica."""
    with _bloqueio_viagens():
        dados = _carregar_json_seguro(VIAGENS_FILE, {})
        usuarios = dados.setdefault("usuarios", {})
        if user_id not in usuarios:
            usuarios[user_id] = {
                "perfil": perfil or {"id": user_id, "nome": "Viajante"},
                "roteiros": [],
            }

        usuarios[user_id]["roteiros"].insert(0, roteiro)
        try:
            _gravar_json_atomico(VIAGENS_FILE, dados)
        except Exception as exc:
            logger.error("Falha ao salvar nova viagem para o usuário %s: %s", user_id, exc)


def atualizar_visitas_roteiro(
    user_id: str,
    roteiro_id: str,
    atrativos_visitados: list[str],
    gastronomia_visitada: list[str],
) -> dict[str, Any] | None:
    """Atualiza a lista de atrativos e estabelecimentos gastronômicos visitados de um roteiro no JSON."""
    with _bloqueio_viagens():
        dados = _carregar_json_seguro(VIAGENS_FILE, {})
        usuarios = dados.get("usuarios", {})
        usuario = usuarios.get(user_id)
        if not usuario:
            return None

        roteiro_alvo = None
        for r in usuario.get("roteiros", []):
            if r.get("id") == roteiro_id:
                r["atrativos_visitados"] = atrativos_visitados
                r["gastronomia_visitada"] = gastronomia_visitada
                roteiro_alvo = r
                break

        if roteiro_alvo:
            try:
                _gravar_json_atomico(VIAGENS_FILE, dados)
                return roteiro_alvo
            except Exception as exc:
                logger.error("Falha ao atualizar visitas do roteiro %s: %s", roteiro_id, exc)
                return None
        return None


def excluir_viagem_usuario(user_id: str, roteiro_id: str) -> bool:
    """Exclui um roteiro específico do histórico persistido do usuário."""
    with _bloqueio_viagens():
        dados = _carregar_json_seguro(VIAGENS_FILE, {})
        usuarios = dados.get("usuarios", {})
        usuario = usuarios.get(user_id)
        if not usuario:
            return False

        roteiros_originais = usuario.get("roteiros", [])
        roteiros_filtrados = [r for r in roteiros_originais if r.get("id") != roteiro_id]

        if len(roteiros_filtrados) == len(roteiros_originais):
            return False

        usuario["roteiros"] = roteiros_filtrados
        try:
            _gravar_json_atomico(VIAGENS_FILE, dados)
            return True
        except Exception as exc:
            logger.error("Falha ao excluir roteiro %s do usuário %s: %s", roteiro_id, user_id, exc)
            return False


# ── Wrappers Assíncronos Non-Blocking (Descarregamento do Event Loop via asyncio.to_thread) ──


async def carregar_viagens_usuario_async(user_id: str) -> list[dict[str, Any]]:
    """Carrega os roteiros de um usuário em thread separada para não bloquear o event loop assíncrono."""
    return await asyncio.to_thread(carregar_viagens_usuario, user_id)


async def salvar_nova_viagem_async(
    user_id: str, roteiro: dict[str, Any], perfil: dict[str, Any] | None = None
) -> None:
    """Salva um novo roteiro em thread separada de forma não-bloqueante."""
    await asyncio.to_thread(salvar_nova_viagem, user_id, roteiro, perfil)


async def atualizar_visitas_roteiro_async(
    user_id: str,
    roteiro_id: str,
    atrativos_visitados: list[str],
    gastronomia_visitada: list[str],
) -> dict[str, Any] | None:
    """Atualiza as marcações de visitação em thread separada de forma não-bloqueante."""
    return await asyncio.to_thread(
        atualizar_visitas_roteiro,
        user_id,
        roteiro_id,
        atrativos_visitados,
        gastronomia_visitada,
    )


async def excluir_viagem_usuario_async(user_id: str, roteiro_id: str) -> bool:
    """Exclui um roteiro em thread separada de forma não-bloqueante."""
    return await asyncio.to_thread(excluir_viagem_usuario, user_id, roteiro_id)


async def limpar_dados_visitante_async(user_id: str) -> bool:
    """Limpa dados de visitante em thread separada de forma não-bloqueante."""
    return await asyncio.to_thread(limpar_dados_visitante, user_id)


async def limpar_todos_visitantes_expirados_async(
    max_idade_segundos: float = TTL_VISITANTE_SEGUNDOS,
) -> int:
    """Purga dados de visitantes expirados em thread separada de forma não-bloqueante."""
    return await asyncio.to_thread(limpar_todos_visitantes_expirados, max_idade_segundos)


async def contar_total_roteiros_sistema_async() -> int:
    """Conta total de roteiros no sistema em thread separada de forma não-bloqueante."""
    return await asyncio.to_thread(contar_total_roteiros_sistema)


async def contar_total_roteiros_usuario_async(user_id: str) -> int:
    """Conta total de roteiros do usuário em thread separada de forma não-bloqueante."""
    return await asyncio.to_thread(contar_total_roteiros_usuario, user_id)
