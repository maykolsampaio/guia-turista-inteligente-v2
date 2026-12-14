"""Esquemas Pydantic v2 para validação e serialização de dados de Roteiros e Custos."""

import re
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RoteiroRequest(BaseModel):
    """Payload de entrada estrito para planejamento concorrente de viagem."""

    origem_cidade: Annotated[
        str,
        Field(
            min_length=2,
            max_length=80,
            description="Nome do município de partida",
            examples=["Teresina"],
        ),
    ]
    origem_uf: Annotated[
        str,
        Field(
            min_length=2,
            max_length=2,
            description="Sigla do estado de origem (2 letras)",
            examples=["PI"],
        ),
    ]
    destino_cidade: Annotated[
        str,
        Field(
            min_length=2,
            max_length=80,
            description="Nome do município de chegada",
            examples=["Parnaíba"],
        ),
    ]
    destino_uf: Annotated[
        str,
        Field(
            min_length=2,
            max_length=2,
            description="Sigla do estado de destino (2 letras)",
            examples=["PI"],
        ),
    ]
    dias_estadia: Annotated[
        int,
        Field(
            default=1,
            ge=1,
            le=5,
            description="Quantidade de dias planejados para o roteiro (1 a 5 dias)",
            examples=[2],
        ),
    ] = 1
    estilo_viagem: Annotated[
        str,
        Field(
            default="cultural",
            description="Perfil do viajante: 'cultural', 'gastronomico', 'ecoturismo', 'familia', 'economico'",
            examples=["cultural"],
        ),
    ] = "cultural"
    preferencia_rota: Annotated[
        str,
        Field(
            default="custo_beneficio",
            description="Critério de otimização de rota: 'custo_beneficio' ('mais_rapida') ou 'rodovias_federais' ('mais_economica')",
            examples=["custo_beneficio", "rodovias_federais", "mais_rapida", "mais_economica"],
        ),
    ] = "custo_beneficio"

    @field_validator("preferencia_rota", mode="before")
    @classmethod
    def normalizar_preferencia_rota(cls, valor: Any) -> str:
        if not valor:
            return "custo_beneficio"
        v_limpo = str(valor).strip().lower()
        if v_limpo in ("mais_economica", "economica", "eco", "fuel_efficient"):
            return "mais_economica"
        if v_limpo in ("rodovias_federais", "mais_federais", "federais", "brs"):
            return "rodovias_federais"
        if v_limpo in ("mais_rapida", "rapida"):
            return "mais_rapida"
        if v_limpo in ("custo_beneficio", "beneficio", "custo"):
            return "custo_beneficio"
        return "custo_beneficio"

    @field_validator("estilo_viagem", mode="before")
    @classmethod
    def normalizar_estilo(cls, valor: Any) -> str:
        estilos_validos = {"cultural", "gastronomico", "ecoturismo", "familia", "economico"}
        if not valor:
            return "cultural"
        if isinstance(valor, (list, tuple, set)):
            itens = [
                str(x).strip().lower() for x in valor if str(x).strip().lower() in estilos_validos
            ]
            return ",".join(itens) if itens else "cultural"
        v_limpo = str(valor).strip().lower()
        if "," in v_limpo:
            itens = [x.strip() for x in v_limpo.split(",") if x.strip() in estilos_validos]
            return ",".join(itens) if itens else "cultural"
        return v_limpo if v_limpo in estilos_validos else "cultural"

    @field_validator("origem_uf", "destino_uf", mode="before")
    @classmethod
    def normalizar_uf(cls, valor: Any) -> str:
        """Converte a sigla da UF para caixa alta e remove espaços."""
        if not valor:
            raise ValueError("A UF não pode ser vazia.")
        uf_limpa = str(valor).strip().upper()
        if len(uf_limpa) != 2 or not uf_limpa.isalpha():
            raise ValueError(f"UF inválida: '{valor}'. Deve conter exatamente 2 letras.")
        return uf_limpa

    @field_validator("origem_cidade", "destino_cidade", mode="before")
    @classmethod
    def normalizar_cidade(cls, valor: Any) -> str:
        """Higieniza o nome da cidade removendo espaços extras e sufixos de UF redundantes."""
        if not valor:
            raise ValueError("O nome da cidade deve ser informado.")
        cidade_limpa = str(valor).strip()
        cidade_limpa = re.sub(
            r"\s*[\(\[\{]?[-/,]\s*[A-Za-z]{2}[\)\]\}]?\s*$", "", cidade_limpa
        ).strip()
        cidade_limpa = re.sub(r"\s*\([A-Za-z\s]+\)\s*$", "", cidade_limpa).strip()
        if len(cidade_limpa) < 2:
            raise ValueError("O nome da cidade deve conter no mínimo 2 caracteres.")
        return cidade_limpa


class Coordenadas(BaseModel):
    latitude: float
    longitude: float
    nome_formatado: str


class ClimaInfo(BaseModel):
    temperatura: str = "N/D"
    condicao: str = "Indisponível"
    icone: str = "🌡️"
    vento: str = "N/D"
    sensacao: str = "N/D"
    status: str = "sucesso"


class PercursoInfo(BaseModel):
    distancia: str = "Indisponível"
    distancia_km: float = 0.0
    duracao: str = "Indisponível"
    duracao_segundos: int = 0
    passos: list[str] = []
    geometria: list[list[float]] = Field(default_factory=list)
    status: str = "sucesso"
    provedor: str = "osrm"
    preferencia_rota: str = "mais_rapida"
    criterio_aplicado: str = "mais_rapida"
    total_rotas_encontradas: int = 1
    rotas_alternativas: list[dict[str, Any]] = Field(default_factory=list)
    resumo_comparativo: str = ""


class MapaRotaRequest(BaseModel):
    """Payload para consulta de mapa de rota com sugestão de abastecimento por autonomia."""

    origem_cidade: str = Field(min_length=2, max_length=80, examples=["Teresina"])
    origem_uf: str = Field(min_length=2, max_length=2, examples=["PI"])
    destino_cidade: str = Field(min_length=2, max_length=80, examples=["Recife"])
    destino_uf: str = Field(min_length=2, max_length=2, examples=["PE"])
    tipo_veiculo: str = Field(default="combustao", description="'combustao' ou 'eletrico'")
    preferencia_rota: str = Field(
        default="custo_beneficio",
        description="Critério de otimização de rota: 'custo_beneficio' ('mais_rapida') ou 'rodovias_federais' ('mais_economica')",
        examples=["custo_beneficio", "rodovias_federais", "mais_rapida", "mais_economica"],
    )
    consumo_km_l: float | None = Field(
        default=12.0, gt=0, description="Consumo médio combustão km/l"
    )
    capacidade_tanque_l: float | None = Field(
        default=50.0, gt=0, description="Capacidade do tanque em litros"
    )
    consumo_km_kwh: float | None = Field(default=6.5, gt=0, description="Eficiência EV em km/kWh")
    capacidade_bateria_kwh: float | None = Field(
        default=60.0, gt=0, description="Capacidade da bateria EV em kWh"
    )
    preco_unitario: float | None = Field(
        default=None, gt=0, description="Preço do combustível/energia em R$"
    )
    num_passageiros: int | None = Field(
        default=1, ge=1, le=8, description="Número de ocupantes no veículo para rateio de despesas"
    )

    @field_validator("preferencia_rota", mode="before")
    @classmethod
    def normalizar_preferencia_rota(cls, valor: Any) -> str:
        if not valor:
            return "custo_beneficio"
        v_limpo = str(valor).strip().lower()
        if v_limpo in ("mais_economica", "economica", "eco", "fuel_efficient"):
            return "mais_economica"
        if v_limpo in ("rodovias_federais", "mais_federais", "federais", "brs"):
            return "rodovias_federais"
        if v_limpo in ("mais_rapida", "rapida"):
            return "mais_rapida"
        if v_limpo in ("custo_beneficio", "beneficio", "custo"):
            return "custo_beneficio"
        return "custo_beneficio"

    @field_validator("origem_uf", "destino_uf", mode="before")
    @classmethod
    def normalizar_uf(cls, v: Any) -> str:
        if not v:
            raise ValueError("A UF não pode ser vazia.")
        uf_limpa = str(v).strip().upper()
        if len(uf_limpa) != 2 or not uf_limpa.isalpha():
            raise ValueError(f"UF inválida: '{v}'. Deve conter exatamente 2 letras.")
        return uf_limpa

    @field_validator("origem_cidade", "destino_cidade", mode="before")
    @classmethod
    def normalizar_cidade(cls, valor: Any) -> str:
        if not valor:
            raise ValueError("O nome da cidade deve ser informado.")
        cidade_limpa = str(valor).strip()
        cidade_limpa = re.sub(
            r"\s*[\(\[\{]?[-/,]\s*[A-Za-z]{2}[\)\]\}]?\s*$", "", cidade_limpa
        ).strip()
        cidade_limpa = re.sub(r"\s*\([A-Za-z\s]+\)\s*$", "", cidade_limpa).strip()
        if len(cidade_limpa) < 2:
            raise ValueError("O nome da cidade deve conter no mínimo 2 caracteres.")
        return cidade_limpa


class ParadaSugerida(BaseModel):
    """Parada estratégica sugerida com base na autonomia calculada do veículo."""

    ordem: int = 1
    tipo: str = "combustivel"  # "combustivel" | "eletrico"
    km_rota: float = 0.0
    distancia_acumulada_str: str = ""
    lat: float = 0.0
    lon: float = 0.0
    nome: str = ""
    endereco: str = ""
    brand: str = ""
    combustiveis: list[str] = Field(default_factory=list)
    tomadas: str = ""
    tensao: str = ""
    rede: str = ""
    nivel_estimado_chegada_pct: int = 18
    quantidade_sugerida: float = 0.0
    unidade_energia: str = "L"
    tempo_estimado_parada_min: int = 10
    custo_estimado_parada: float = 0.0
    motivo_sugestao: str = ""


class PlanoAbastecimento(BaseModel):
    """Plano inteligente de abastecimento sugerido pela autonomia do veículo."""

    necessita_parada: bool = False
    total_paradas: int = 0
    autonomia_veiculo_km: float = 0.0
    distancia_total_km: float = 0.0
    margem_seguranca_km: float = 0.0
    mensagem_status: str = ""
    recomendacao: str = ""
    paradas: list[ParadaSugerida] = Field(default_factory=list)


class PostoInfo(BaseModel):
    """Representa um posto de combustível, eletroposto ou parada estratégica na rota."""

    id: int = 0
    tipo: str  # "combustivel" | "eletrico"
    nome: str
    lat: float
    lon: float
    endereco: str = ""
    # Campos específicos por tipo (opcionais)
    combustiveis: list[str] = Field(default_factory=list)
    brand: str = ""
    tomadas: str = ""
    tensao: str = ""
    corrente: str = ""
    rede: str = ""
    # Detalhes de Parada Estratégica por Autonomia
    ordem_parada: int | None = None
    km_rota: float | None = None
    distancia_acumulada_str: str | None = None
    nivel_estimado_pct: int | None = None
    quantidade_sugerida: float | None = None
    unidade_energia: str | None = None
    tempo_parada_min: int | None = None
    custo_parada: float | None = None
    motivo: str | None = None


class AltimetriaInfo(BaseModel):
    """Informações e métricas de topografia, altimetria e relevo da rota."""

    altitude_origem_m: float = 0.0
    altitude_destino_m: float = 0.0
    altitude_minima_m: float = 0.0
    altitude_maxima_m: float = 0.0
    desnivel_m: float = 0.0
    desnivel_liquido_m: float = 0.0
    ganho_elevacao_m: float = 0.0
    perda_elevacao_m: float = 0.0
    perfil_relevo: str = "plano"  # "serra_subida", "serra_descida", "ondulado", "plano"
    impacto_consumo_pct: float = 0.0
    descricao_relevo: str = "Relevo padrão."
    consumo_nominal: float = 12.0
    consumo_efetivo_ajustado: float = 12.0
    consumo_corrigido: float = 12.0
    unidade_consumo: str = "km/l"
    pontos_altimetria: list[float] = Field(default_factory=list)


class CustosRequest(BaseModel):
    """Payload para a calculadora de custos de viagem (Combustão ou Elétrico)."""

    distancia_km: Annotated[float, Field(gt=0, description="Distância rodoviária em km")]
    tipo_veiculo: Annotated[
        str, Field(default="combustao", description="Propulsão: 'combustao' ou 'eletrico'")
    ] = "combustao"
    tipo_combustivel: Annotated[
        str, Field(default="gasolina", description="Tipo de combustível ou eletricidade")
    ] = "gasolina"

    # Parâmetros para Veículo a Combustão
    consumo_km_l: Annotated[
        float | None, Field(default=12.0, gt=0, description="Média de consumo em km/l")
    ] = 12.0
    capacidade_tanque_l: Annotated[
        float | None, Field(default=50.0, gt=0, description="Capacidade do tanque em litros")
    ] = 50.0
    preco_litro: Annotated[
        float | None, Field(default=5.90, gt=0, description="Preço do litro em R$")
    ] = 5.90

    # Parâmetros para Veículo Elétrico (EV)
    consumo_km_kwh: Annotated[
        float | None, Field(default=6.5, gt=0, description="Eficiência em km/kWh")
    ] = 6.5
    capacidade_bateria_kwh: Annotated[
        float | None, Field(default=60.0, gt=0, description="Capacidade da bateria em kWh")
    ] = 60.0
    preco_kwh: Annotated[
        float | None, Field(default=0.90, gt=0, description="Preço do kWh em R$")
    ] = 0.90

    # Contexto Geográfico
    origem_uf: Annotated[str | None, Field(default=None, description="UF de origem")] = None
    destino_uf: Annotated[str | None, Field(default=None, description="UF de destino")] = None
    num_passageiros: Annotated[
        int | None,
        Field(default=1, ge=1, le=8, description="Número de ocupantes no veículo para rateio"),
    ] = 1

    # Parâmetros Opcionais de Altimetria e Relevo
    cidade_origem: Annotated[str | None, Field(default=None, description="Cidade de origem")] = None
    cidade_destino: Annotated[str | None, Field(default=None, description="Cidade de destino")] = (
        None
    )
    pontos_altimetria: Annotated[
        list[float] | None, Field(default=None, description="Altitudes da rota")
    ] = None
    ganho_elevacao_m: Annotated[
        float | None, Field(default=None, description="Ganho de elevação acumulado")
    ] = None
    perda_elevacao_m: Annotated[
        float | None, Field(default=None, description="Perda de elevação acumulada")
    ] = None
    altitude_origem_m: Annotated[
        float | None, Field(default=None, description="Altitude de origem")
    ] = None
    altitude_destino_m: Annotated[
        float | None, Field(default=None, description="Altitude de destino")
    ] = None
    perfil_relevo: Annotated[
        str | None, Field(default=None, description="Classificação de relevo")
    ] = None
    impacto_consumo_pct: Annotated[
        float | None, Field(default=None, description="Impacto percentual no consumo")
    ] = None
    desnivel_m: Annotated[
        float | None, Field(default=None, description="Desnível líquido em metros")
    ] = None
    descricao_relevo: Annotated[
        str | None, Field(default=None, description="Descrição detalhada do relevo")
    ] = None


class ESGInfo(BaseModel):
    """Métricas de Sustentabilidade, Emissões de CO2 e Compensação Ecológica."""

    emissao_co2_kg: float = 0.0
    emissao_evitada_kg: float = 0.0
    arvores_compensacao: float = 0.0
    classificacao_esg: str = "Moderado"
    descricao_esg: str = ""


class RateioInfo(BaseModel):
    """Métricas de divisão de custos e rateio de viagem por passageiros."""

    num_passageiros: int = 1
    cota_por_passageiro: float = 0.0
    mensagem_compartilhamento: str = ""


class CustosResponse(BaseModel):
    """Resposta consolidada da calculadora de custos com Altimetria e Relevo."""

    distancia_km: float
    tipo_veiculo: str
    tipo_combustivel: str

    # Métricas Energéticas
    quantidade_energia: float
    unidade_energia: str
    custo_energia: float
    autonomia_estimada_km: float
    paradas_estimadas: int

    # Compatibilidade retroativa
    litros_necessarios: float = 0.0
    custo_combustivel: float = 0.0

    # Altimetria e Relevo
    altimetria: AltimetriaInfo | None = None

    # Indicadores ESG e Sustentabilidade
    esg: ESGInfo | None = None

    # Rateio e Divisão de Despesas
    rateio: RateioInfo | None = None

    # Custo Total Consolidado
    custo_total_estimado: float


class MapaRotaResponse(BaseModel):
    """Resposta consolidada com geometria da rota e paradas sugeridas por autonomia."""

    origem: str
    destino: str
    lat_origem: float
    lon_origem: float
    lat_destino: float
    lon_destino: float
    distancia: str
    distancia_km: float
    duracao: str
    geometria: list[list[float]] = Field(default_factory=list)
    postos: list[PostoInfo] = Field(default_factory=list)
    total_postos: int = 0
    tipo_veiculo: str = "combustao"
    preferencia_rota: str = "mais_rapida"
    criterio_aplicado: str = "mais_rapida"
    total_rotas_encontradas: int = 1
    rotas_alternativas: list[dict[str, Any]] = Field(default_factory=list)
    resumo_comparativo: str = ""
    rota_ecologica_disponivel: bool = False
    altimetria: AltimetriaInfo | None = None
    custos_estimados: CustosResponse | None = None
    plano_abastecimento: PlanoAbastecimento | None = None
    status: str = "sucesso"


class VisitasUpdateRequest(BaseModel):
    """Payload para atualização de atrativos e restaurantes visitados."""

    atrativos_visitados: list[str] = Field(default_factory=list)
    gastronomia_visitada: list[str] = Field(default_factory=list)


class CompartilharRequest(BaseModel):
    """Payload para exportação e compartilhamento de roteiro."""

    canal: str = Field(default="email", description="Canal de despacho (email, webhook)")
    destinatario: str = Field(default="", description="Destinatário ou endpoint de destino")


class CompartilharResponse(BaseModel):
    """Confirmação de despacho de compartilhamento."""

    sucesso: bool = True
    mensagem: str
    roteiro_id: str


class RoteiroResponse(BaseModel):
    """Resposta consolidada com texto descritivo, paradas, gastronomia e telemetria."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    criado_em: str
    origem: str
    destino: str
    origem_coords: Coordenadas
    destino_coords: Coordenadas
    clima: ClimaInfo
    percurso: PercursoInfo

    # Elemento 1: Texto Descritivo sobre o local
    descricao_destino: str = ""

    # Elemento 2: Roteiro de Paradas & Pontos Turísticos
    atrativos_recomendados: list[str] = Field(default_factory=list)
    atrativos_visitados: list[str] = Field(default_factory=list)

    # Elemento 3: Restaurantes, Pizzarias e Lanchonetes
    gastronomia_recomendada: list[str] = Field(default_factory=list)
    gastronomia_visitada: list[str] = Field(default_factory=list)

    # Parâmetros de IA Generativa
    dias_estadia: int = 1
    estilo_viagem: str = "cultural"

    # Guia textual compatível
    guia_turistico: str = ""

    diagnostico: dict[str, Any] = Field(default_factory=dict)


class GuiaStreamRequest(BaseModel):
    """Payload para geração interativa de guia turístico via Server-Sent Events (SSE)."""

    destino: Annotated[
        str, Field(min_length=2, max_length=100, description="Nome do destino turístico")
    ]
    dias_estadia: Annotated[
        int, Field(default=1, ge=1, le=5, description="Quantidade de dias planejados")
    ] = 1
    estilo_viagem: Annotated[str, Field(default="cultural", description="Perfil do viajante")] = (
        "cultural"
    )
    temperatura: str = Field(default="", description="Temperatura meteorológica atual")
    condicao_clima: str = Field(default="", description="Condição do tempo (ex: Ensolarado, Chuva)")
    vento: str = Field(default="", description="Velocidade e direção dos ventos")
    sensacao: str = Field(default="", description="Sensação térmica percebida")
    atrativos: list[str] = Field(default_factory=list, description="Atrativos sugeridos no destino")
    gastronomia: list[str] = Field(
        default_factory=list, description="Polos gastronômicos recomendados"
    )

    @field_validator("estilo_viagem", mode="before")
    @classmethod
    def normalizar_estilo(cls, valor: Any) -> str:
        estilos_validos = {"cultural", "gastronomico", "ecoturismo", "familia", "economico"}
        if not valor:
            return "cultural"
        if isinstance(valor, (list, tuple, set)):
            itens = [
                str(x).strip().lower() for x in valor if str(x).strip().lower() in estilos_validos
            ]
            return ",".join(itens) if itens else "cultural"
        v_limpo = str(valor).strip().lower()
        if "," in v_limpo:
            itens = [x.strip() for x in v_limpo.split(",") if x.strip() in estilos_validos]
            return ",".join(itens) if itens else "cultural"
        return v_limpo if v_limpo in estilos_validos else "cultural"


class ExportarGPXRequest(BaseModel):
    """Payload para exportação da rota no formato padrão GPX 1.1 para navegadores GPS."""

    origem: Annotated[
        str, Field(min_length=2, max_length=150, description="Nome da cidade de origem")
    ]
    destino: Annotated[
        str, Field(min_length=2, max_length=150, description="Nome da cidade de destino")
    ]
    geometria: list[list[float]] = Field(
        default_factory=list,
        description="Lista de coordenadas [latitude, longitude] do traçado rodoviário",
    )
    distancia_km: float | None = Field(
        default=None, ge=0, description="Distância total percorrida em quilômetros"
    )
    paradas: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Postos de abastecimento ou recarga estratégica sugeridos",
    )
    altitudes: list[float] | None = Field(
        default=None,
        description="Perfil altimétrico em metros correspondente à rota",
    )
