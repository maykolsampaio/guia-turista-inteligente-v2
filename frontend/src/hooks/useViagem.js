import { useState, useRef, useCallback, useEffect } from 'react';
import {
  detectarServidorAtivo,
  buscarMinhasViagens,
  planejarRoteiro,
  buscarTelemetria,
  calcularCustosAPI,
  buscarMapaRota,
  excluirViagemAPI,
} from '../services/api';

/**
 * Hook customizado para orquestração completa do ciclo de vida da viagem.
 * 
 * Gerencia:
 * - Planejamento assíncrono com IA e geometria rodoviária
 * - Cancelamento seguro de requisições incompletas (AbortController)
 * - Trava anti-duplo clique e controle de concorrência
 * - Histórico de viagens e telemetria associada
 * - Recálculo dinâmico de paradas e autonomia no mapa
 */
export function useViagem(userIdAtivo) {
  const [apiStatus, setApiStatus] = useState({ online: false, url: 'http://localhost:8001' });
  const [roteiroAtual, setRoteiroAtual] = useState(null);
  const [custosCalculados, setCustosCalculados] = useState(null);
  const [viagens, setViagens] = useState([]);
  const [telemetria, setTelemetria] = useState(null);
  const [loading, setLoading] = useState(false);

  // Estado do Mapa de Rota e Altimetria
  const [dadosMapa, setDadosMapa] = useState(null);
  const [carregandoMapa, setCarregandoMapa] = useState(false);
  const [erroMapa, setErroMapa] = useState(null);
  const [tipoVeiculoAtivo, setTipoVeiculoAtivo] = useState('combustao');
  const [preferenciaRotaAtiva, setPreferenciaRotaAtiva] = useState('mais_rapida');

  // Localização do usuário para centralização do mapa
  const [localizacaoUsuario, setLocalizacaoUsuario] = useState({
    lat: -4.2733,
    lon: -41.7769,
    cidade: 'Piripiri',
    uf: 'PI',
    zoom: 9,
  });

  // Aba ativa de visualização de resultados ('todos', 'mapa', 'guia')
  const [abaAtiva, setAbaAtiva] = useState('todos');

  // Controle de concorrência e cancelamento
  const abortControllerRef = useRef(null);
  const isSubmittingRef = useRef(false);

  // Carregamento inicial de viagens e telemetria
  useEffect(() => {
    let ativo = true;

    async function carregarDados() {
      try {
        const server = await detectarServidorAtivo();
        if (!ativo) return;
        setApiStatus({ online: server.online, url: server.url });

        if (server.online && userIdAtivo) {
          try {
            const lista = await buscarMinhasViagens(userIdAtivo);
            if (ativo) setViagens(lista);
          } catch {
            if (ativo) setViagens([]);
          }

          try {
            const telem = await buscarTelemetria(userIdAtivo);
            if (ativo) setTelemetria(telem);
          } catch {
            // Sem telemetria inicial
          }
        }
      } catch {
        if (ativo) setApiStatus((prev) => ({ ...prev, online: false }));
      }
    }

    carregarDados();

    return () => {
      ativo = false;
    };
  }, [userIdAtivo]);

  // Cancela a requisição em andamento descartando dados parciais
  const cancelarRequisicao = useCallback((addToast) => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    isSubmittingRef.current = false;
    setLoading(false);
    setCarregandoMapa(false);
    addToast?.('Requisição cancelada: viagem incompleta descartada.', 'info');
  }, []);

  // Planejamento integrado de viagem com IA e rota rodoviária
  const planejarViagem = useCallback(
    async (formData, usuario, addToast) => {
      // 1. Bloqueio absoluto de múltiplos cliques simultâneos
      if (isSubmittingRef.current || loading || carregandoMapa) {
        return;
      }
      isSubmittingRef.current = true;

      // 2. Aborta qualquer requisição anterior pendente
      if (abortControllerRef.current) {
        try {
          abortControllerRef.current.abort();
        } catch {
          /* ignore */
        }
      }
      const controller = new AbortController();
      abortControllerRef.current = controller;

      setLoading(true);
      setCarregandoMapa(true);
      setErroMapa(null);
      setTipoVeiculoAtivo(formData.tipo_veiculo || 'combustao');
      setPreferenciaRotaAtiva(formData.preferencia_rota || 'custo_beneficio');

      try {
        const userId = usuario?.id || 'visitante-demo';

        // Dispara requisições em paralelo com tratamento resiliente
        const roteiroPromise = planejarRoteiro(
          {
            origem_cidade: formData.origem_cidade,
            origem_uf: formData.origem_uf,
            destino_cidade: formData.destino_cidade,
            destino_uf: formData.destino_uf,
            dias_estadia: formData.dias_estadia || 1,
            estilo_viagem: formData.estilo_viagem || 'cultural,gastronomico',
            preferencia_rota: formData.preferencia_rota || 'custo_beneficio',
          },
          userId,
          { signal: controller.signal }
        );

        const mapaPromise = buscarMapaRota(
          {
            origem_cidade: formData.origem_cidade,
            origem_uf: formData.origem_uf,
            destino_cidade: formData.destino_cidade,
            destino_uf: formData.destino_uf,
            tipo_veiculo: formData.tipo_veiculo || 'combustao',
            preferencia_rota: formData.preferencia_rota || 'custo_beneficio',
            consumo_km_l: formData.tipo_veiculo === 'eletrico' ? undefined : formData.consumo,
            capacidade_tanque_l: formData.capacidade_tanque_l,
            consumo_km_kwh: formData.tipo_veiculo === 'eletrico' ? formData.consumo : undefined,
            capacidade_bateria_kwh: formData.capacidade_bateria_kwh,
            preco_unitario: formData.preco_unitario,
            num_passageiros: formData.num_passageiros || 1,
          },
          { signal: controller.signal }
        );

        const [roteiroRes, mapaRes] = await Promise.allSettled([roteiroPromise, mapaPromise]);

        if (controller.signal.aborted) {
          return;
        }

        if (roteiroRes.status === 'rejected' && mapaRes.status === 'rejected') {
          throw roteiroRes.reason || mapaRes.reason || new Error('Falha ao processar planejamento da viagem.');
        }

        const roteiroData = roteiroRes.status === 'fulfilled' ? roteiroRes.value : null;
        const mapaData = mapaRes.status === 'fulfilled' ? mapaRes.value : null;

        if (roteiroData) {
          setRoteiroAtual(roteiroData);
        }

        if (mapaData) {
          setDadosMapa(mapaData);
          setErroMapa(null);
        } else if (mapaRes.status === 'rejected') {
          const msg = mapaRes.reason?.message || 'Falha ao traçar geometria da rota.';
          setErroMapa(msg);
          addToast?.(`Aviso: O roteiro foi gerado, mas o mapa rodoviário encontrou instabilidade (${msg}).`, 'warning');
        }

        if (roteiroRes.status === 'rejected') {
          const msg = roteiroRes.reason?.message || 'Falha ao gerar guia com IA.';
          addToast?.(`Aviso: O mapa e paradas foram calculados, mas o guia com IA não pôde ser gerado (${msg}).`, 'warning');
        }

        if (roteiroData && mapaData) {
          addToast?.('Viagem planejada com sucesso! Roteiro e mapa de rota integrados.', 'success');
        }

        // Cálculo dos custos de viagem baseado na distância real e altimetria
        const distanciaNum =
          mapaData?.distancia_km ||
          parseFloat(roteiroData?.percurso?.distancia?.replace(' km', '').replace(',', '.')) ||
          null;

        if (distanciaNum && !controller.signal.aborted) {
          try {
            const payloadCustos = {
              distancia_km: distanciaNum,
              tipo_veiculo: formData.tipo_veiculo,
              origem_uf: formData.origem_uf,
              destino_uf: formData.destino_uf,
              tipo_combustivel: formData.tipo_combustivel,
              cidade_origem: formData.origem_cidade,
              cidade_destino: formData.destino_cidade,
              ...(formData.tipo_veiculo === 'eletrico'
                ? { consumo_km_kwh: formData.consumo }
                : { consumo_km_l: formData.consumo }),
              ...(formData.preco_unitario
                ? { preco_litro: formData.preco_unitario, preco_kwh: formData.preco_unitario }
                : {}),
              ...(formData.capacidade_tanque_l ? { capacidade_tanque_l: formData.capacidade_tanque_l } : {}),
              ...(formData.capacidade_bateria_kwh ? { capacidade_bateria_kwh: formData.capacidade_bateria_kwh } : {}),
              num_passageiros: formData.num_passageiros || 1,
              ...(mapaData?.altimetria
                ? {
                    altitude_origem_m: mapaData.altimetria.altitude_origem_m,
                    altitude_destino_m: mapaData.altimetria.altitude_destino_m,
                    altitude_minima_m: mapaData.altimetria.altitude_minima_m,
                    altitude_maxima_m: mapaData.altimetria.altitude_maxima_m,
                    ganho_elevacao_m: mapaData.altimetria.ganho_elevacao_m,
                    perda_elevacao_m: mapaData.altimetria.perda_elevacao_m,
                    perfil_relevo: mapaData.altimetria.perfil_relevo,
                    impacto_consumo_pct: mapaData.altimetria.impacto_consumo_pct,
                    desnivel_m: mapaData.altimetria.desnivel_m,
                    descricao_relevo: mapaData.altimetria.descricao_relevo,
                    pontos_altimetria: mapaData.altimetria.pontos_altimetria,
                  }
                : {}),
            };
            const custosData = await calcularCustosAPI(payloadCustos);
            if (!controller.signal.aborted) {
              setCustosCalculados(custosData);
            }
          } catch {
            if (!controller.signal.aborted && mapaData?.custos_estimados) {
              setCustosCalculados(mapaData.custos_estimados);
            }
          }
        }

        // Sincronização em segundo plano de viagens e telemetria
        if (!controller.signal.aborted) {
          const [resViagens, resTelem] = await Promise.allSettled([
            buscarMinhasViagens(userId),
            buscarTelemetria(userId),
          ]);
          if (resViagens.status === 'fulfilled') {
            setViagens(resViagens.value);
          }
          if (resTelem.status === 'fulfilled') {
            setTelemetria(resTelem.value);
          }
        }
      } catch (err) {
        if (err.name === 'AbortError' || controller.signal.aborted) {
          addToast?.('Requisição cancelada: viagem incompleta descartada.', 'info');
          return;
        }
        if (err.status === 409) {
          addToast?.(err.message || 'Já existe uma requisição em andamento.', 'warning');
        } else if (err.status === 422) {
          addToast?.(`Erro de validação (Pydantic): ${err.message}`, 'error');
        } else {
          addToast?.(err.message || 'Falha ao processar planejamento da viagem.', 'error');
          setErroMapa(err.message);
        }
      } finally {
        if (abortControllerRef.current === controller) {
          abortControllerRef.current = null;
          isSubmittingRef.current = false;
          setLoading(false);
          setCarregandoMapa(false);
        }
      }
    },
    [loading, carregandoMapa]
  );

  // Alterna o tipo de veículo no próprio mapa recalculando rota e autonomia
  const alternarTipoVeiculoNoMapa = useCallback(
    async (novoTipo, addToast) => {
      if (!dadosMapa || !roteiroAtual) return;
      setTipoVeiculoAtivo(novoTipo);
      setCarregandoMapa(true);
      try {
        const mapaData = await buscarMapaRota({
          origem_cidade: dadosMapa.origem.split(',')[0].trim(),
          origem_uf:
            roteiroAtual.origem_coords?.nome_formatado?.split(',').pop()?.trim().slice(-2) || 'PI',
          destino_cidade: dadosMapa.destino.split(',')[0].trim(),
          destino_uf:
            roteiroAtual.destino_coords?.nome_formatado?.split(',').pop()?.trim().slice(-2) || 'CE',
          tipo_veiculo: novoTipo,
          preferencia_rota: preferenciaRotaAtiva || dadosMapa?.preferencia_rota || 'custo_beneficio',
        });
        setDadosMapa(mapaData);

        if (mapaData?.custos_estimados) {
          setCustosCalculados(mapaData.custos_estimados);
        } else if (mapaData?.distancia_km) {
          const custosData = await calcularCustosAPI({
            distancia_km: mapaData.distancia_km,
            tipo_veiculo: novoTipo,
            origem_uf: 'PI',
            destino_uf: 'CE',
            num_passageiros: custosCalculados?.rateio?.num_passageiros || 1,
            ...(mapaData.altimetria
              ? {
                  altitude_origem_m: mapaData.altimetria.altitude_origem_m,
                  altitude_destino_m: mapaData.altimetria.altitude_destino_m,
                  altitude_minima_m: mapaData.altimetria.altitude_minima_m,
                  altitude_maxima_m: mapaData.altimetria.altitude_maxima_m,
                  ganho_elevacao_m: mapaData.altimetria.ganho_elevacao_m,
                  perda_elevacao_m: mapaData.altimetria.perda_elevacao_m,
                  perfil_relevo: mapaData.altimetria.perfil_relevo,
                  impacto_consumo_pct: mapaData.altimetria.impacto_consumo_pct,
                  desnivel_m: mapaData.altimetria.desnivel_m,
                  descricao_relevo: mapaData.altimetria.descricao_relevo,
                  pontos_altimetria: mapaData.altimetria.pontos_altimetria,
                }
              : {}),
          });
          setCustosCalculados(custosData);
        }
        addToast?.(
          `Paradas e autonomia recalculadas para veículo a ${novoTipo === 'eletrico' ? 'eletricidade' : 'combustão'}!`,
          'info'
        );
      } catch (err) {
        addToast?.(err.message || 'Erro ao recalcular paradas no mapa.', 'error');
      } finally {
        setCarregandoMapa(false);
      }
    },
    [dadosMapa, roteiroAtual, preferenciaRotaAtiva, custosCalculados]
  );

  // Alterna a preferência de rota (mais rápida vs mais econômica) no próprio mapa recalculando rota
  const alternarPreferenciaRotaNoMapa = useCallback(
    async (novaPreferencia, addToast) => {
      if (!dadosMapa || !roteiroAtual) return;
      setPreferenciaRotaAtiva(novaPreferencia);
      setCarregandoMapa(true);
      try {
        const origemCidade = dadosMapa.origem.split(',')[0].trim();
        const origemUf =
          roteiroAtual.origem_coords?.nome_formatado?.split(',').pop()?.trim().slice(-2) || 'PI';
        const destinoCidade = dadosMapa.destino.split(',')[0].trim();
        const destinoUf =
          roteiroAtual.destino_coords?.nome_formatado?.split(',').pop()?.trim().slice(-2) || 'CE';

        const mapaData = await buscarMapaRota({
          origem_cidade: origemCidade,
          origem_uf: origemUf,
          destino_cidade: destinoCidade,
          destino_uf: destinoUf,
          tipo_veiculo: tipoVeiculoAtivo,
          preferencia_rota: novaPreferencia,
        });
        setDadosMapa(mapaData);

        if (mapaData?.custos_estimados) {
          setCustosCalculados(mapaData.custos_estimados);
        } else if (mapaData?.distancia_km) {
          const custosData = await calcularCustosAPI({
            distancia_km: mapaData.distancia_km,
            tipo_veiculo: tipoVeiculoAtivo,
            origem_uf: origemUf,
            destino_uf: destinoUf,
            num_passageiros: custosCalculados?.rateio?.num_passageiros || 1,
            ...(mapaData.altimetria
              ? {
                  altitude_origem_m: mapaData.altimetria.altitude_origem_m,
                  altitude_destino_m: mapaData.altimetria.altitude_destino_m,
                  altitude_minima_m: mapaData.altimetria.altitude_minima_m,
                  altitude_maxima_m: mapaData.altimetria.altitude_maxima_m,
                  ganho_elevacao_m: mapaData.altimetria.ganho_elevacao_m,
                  perda_elevacao_m: mapaData.altimetria.perda_elevacao_m,
                  perfil_relevo: mapaData.altimetria.perfil_relevo,
                  impacto_consumo_pct: mapaData.altimetria.impacto_consumo_pct,
                  desnivel_m: mapaData.altimetria.desnivel_m,
                  descricao_relevo: mapaData.altimetria.descricao_relevo,
                  pontos_altimetria: mapaData.altimetria.pontos_altimetria,
                }
              : {}),
          });
          setCustosCalculados(custosData);
        }
        const rotulo =
          novaPreferencia === 'rodovias_federais' || novaPreferencia === 'mais_economica'
            ? 'Sugestão 02'
            : 'Sugestão 01';
        addToast?.(
          `Rota alternada para ${rotulo}! ${mapaData?.resumo_comparativo || ''}`.trim(),
          'info'
        );
      } catch (err) {
        addToast?.(err.message || 'Erro ao alternar preferência de rota.', 'error');
      } finally {
        setCarregandoMapa(false);
      }
    },
    [dadosMapa, roteiroAtual, tipoVeiculoAtivo, custosCalculados]
  );

  // Seleciona viagem salva do histórico e sincroniza automaticamente a rota no mapa
  const selecionarViagem = useCallback(
    async (v) => {
      setRoteiroAtual(v);
      try {
        setCarregandoMapa(true);
        const origemCidade = v.origem.split(',')[0].trim();
        const origemUf = v.origem_coords?.nome_formatado?.split(',').pop()?.trim().slice(-2) || 'PI';
        const destinoCidade = v.destino.split(',')[0].trim();
        const destinoUf = v.destino_coords?.nome_formatado?.split(',').pop()?.trim().slice(-2) || 'CE';

        const mapaData = await buscarMapaRota({
          origem_cidade: origemCidade,
          origem_uf: origemUf,
          destino_cidade: destinoCidade,
          destino_uf: destinoUf,
          tipo_veiculo: tipoVeiculoAtivo,
          preferencia_rota: v.percurso?.preferencia_rota || preferenciaRotaAtiva || 'custo_beneficio',
        });
        setDadosMapa(mapaData);
        if (mapaData?.custos_estimados) {
          setCustosCalculados(mapaData.custos_estimados);
        }
      } catch {
        // Ignora falha de mapa ao restaurar histórico
      } finally {
        setCarregandoMapa(false);
      }
    },
    [tipoVeiculoAtivo]
  );

  const atualizarRoteiro = useCallback((roteiroAtualizado) => {
    setRoteiroAtual(roteiroAtualizado);
    setViagens((prevViagens) =>
      prevViagens.map((v) => (v.id === roteiroAtualizado.id ? roteiroAtualizado : v))
    );
  }, []);

  const atualizarHistorico = useCallback(async (userId, addToast) => {
    try {
      const lista = await buscarMinhasViagens(userId || 'visitante-demo');
      setViagens(lista);
      buscarTelemetria(userId || 'visitante-demo').then(setTelemetria).catch(() => {});
      addToast?.('Histórico de viagens sincronizado!', 'info');
    } catch {
      addToast?.('Erro ao atualizar histórico.', 'error');
    }
  }, []);

  const excluirViagem = useCallback(
    async (viagem, userId, addToast) => {
      if (!viagem?.id) return;
      try {
        await excluirViagemAPI(viagem.id, userId || 'visitante-demo');
        setViagens((prev) => prev.filter((v) => v.id !== viagem.id));
        buscarTelemetria(userId || 'visitante-demo').then(setTelemetria).catch(() => {});
        if (roteiroAtual?.id === viagem.id) {
          setRoteiroAtual(null);
          setDadosMapa(null);
        }
        addToast?.(`Viagem para ${viagem.destino} excluída com sucesso!`, 'info');
      } catch (err) {
        addToast?.(err.message || 'Erro ao excluir viagem.', 'error');
      }
    },
    [roteiroAtual]
  );

  const limparDadosViagem = useCallback(() => {
    setRoteiroAtual(null);
    setDadosMapa(null);
    setCustosCalculados(null);
    setViagens([]);
    setTelemetria(null);
  }, []);

  return {
    apiStatus,
    roteiroAtual,
    setRoteiroAtual,
    custosCalculados,
    viagens,
    setViagens,
    telemetria,
    setTelemetria,
    loading,
    dadosMapa,
    setDadosMapa,
    carregandoMapa,
    erroMapa,
    tipoVeiculoAtivo,
    preferenciaRotaAtiva,
    localizacaoUsuario,
    setLocalizacaoUsuario,
    abaAtiva,
    setAbaAtiva,
    planejarViagem,
    cancelarRequisicao,
    alternarTipoVeiculoNoMapa,
    alternarPreferenciaRotaNoMapa,
    selecionarViagem,
    atualizarRoteiro,
    atualizarHistorico,
    excluirViagem,
    limparDadosViagem,
  };
}

export default useViagem;
