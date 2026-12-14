import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import TelemetriaCard, { formatarDataHoraInicio, formatarDuracao } from './TelemetriaCard';

describe('TelemetriaCard e formatadores de sessão', () => {
  describe('formatarDataHoraInicio', () => {
    it('retorna "Agora" para timestamp ausente ou nulo', () => {
      expect(formatarDataHoraInicio(null)).toBe('Agora');
      expect(formatarDataHoraInicio(undefined)).toBe('Agora');
      expect(formatarDataHoraInicio('')).toBe('Agora');
    });

    it('formata timestamp no padrão dd/mm/aa hh:mm:ss', () => {
      // Cria uma data com dia, mês, ano, hora, minuto, segundo conhecidos
      const dataTeste = new Date(2026, 9, 20, 10, 32, 5); // 20 de outubro de 2026, 10:32:05
      const ts = dataTeste.getTime();
      const resultado = formatarDataHoraInicio(ts);
      expect(resultado).toBe('20/10/26 10:32:05');
    });

    it('formata timestamp em segundos (epoch)', () => {
      const dataTeste = new Date(2026, 9, 20, 15, 5, 9);
      const tsSegundos = dataTeste.getTime() / 1000;
      const resultado = formatarDataHoraInicio(tsSegundos);
      expect(resultado).toBe('20/10/26 15:05:09');
    });
  });

  describe('formatarDuracao', () => {
    it('formata segundos corretamente', () => {
      expect(formatarDuracao(0)).toBe('0s');
      expect(formatarDuracao(45)).toBe('45s');
      expect(formatarDuracao(65)).toBe('1m 05s');
      expect(formatarDuracao(7200)).toBe('120m 00s');
    });
  });

  describe('Renderização do TelemetriaCard', () => {
    it('renderiza corretamente a sessão de Visitante com dd/mm/aa e contagem regressiva de expiração', () => {
      const dataTeste = new Date(2026, 9, 20, 14, 20, 10);
      const mockUsuarioVisitante = {
        id: 'visitante-abc123',
        nome: 'Viajante Convidado',
        e_visitante: true,
      };

      const mockSessao = {
        tempoInicio: dataTeste.getTime(),
        tempoTotalSegundos: 30,
        tempoRestanteSegundos: 7170,
        rede: { tipo: '4G', rtt_ms: 50, status_rede: 'Excelente' },
      };

      render(
        <TelemetriaCard
          telemetria={{
            total_roteiros_sistema: 14,
            uptime_segundos: 120,
            provedores: ['Open-Meteo', 'OSRM', 'Google Gemini'],
          }}
          apiStatus={{ online: true, url: 'http://localhost:8001' }}
          usuario={mockUsuarioVisitante}
          sessaoInfo={mockSessao}
          totalViagens={0}
        />
      );

      // Usuário ativo deve ser Visitante Demo
      expect(screen.getByText('Viajante Convidado')).toBeInTheDocument();
      expect(screen.getByText('(Visitante Demo)')).toBeInTheDocument();

      // Início da Sessão deve ter data e hora dd/mm/aa hh:mm:ss
      expect(screen.getByText('20/10/26 14:20:10')).toBeInTheDocument();

      // Persistência deve ser volátil
      expect(screen.getByText('⏳ Volátil (Sessão 2h)')).toBeInTheDocument();

      // Expiração deve exibir o tempo restante (ex: 119m 30s)
      expect(screen.getByText(/119m 30s restantes/i)).toBeInTheDocument();

      // "Meus Roteiros" não deve aparecer para visitantes
      expect(screen.queryByText('Meus Roteiros:')).toBeNull();
    });

    it('renderiza corretamente usuário Google com Meus Roteiros e sem campo de expiração', () => {
      const dataTeste = new Date(2026, 9, 20, 9, 0, 0);
      const mockUsuarioGoogle = {
        id: 'google-Instrutor-123',
        nome: 'Instrutor Exemplo',
        e_visitante: false,
      };

      const mockSessao = {
        tempoInicio: dataTeste.getTime(),
        tempoTotalSegundos: 3600,
        rede: { tipo: 'WiFi', rtt_ms: 30, status_rede: 'Excelente' },
      };

      render(
        <TelemetriaCard
          telemetria={{
            total_roteiros_sistema: 14,
            total_roteiros_usuario: 5,
            uptime_segundos: 7200,
            provedores: ['Open-Meteo', 'OSRM', 'Google Gemini'],
          }}
          apiStatus={{ online: true, url: 'http://localhost:8001' }}
          usuario={mockUsuarioGoogle}
          sessaoInfo={mockSessao}
          totalViagens={5}
        />
      );

      expect(screen.getByText('Instrutor Exemplo')).toBeInTheDocument();
      expect(screen.getByText('(Google Conectado)')).toBeInTheDocument();
      expect(screen.getByText('20/10/26 09:00:00')).toBeInTheDocument();
      expect(screen.getByText('💾 Permanente (Conta Google)')).toBeInTheDocument();
      expect(screen.getByText('Meus Roteiros:')).toBeInTheDocument();
      expect(screen.getByText('📁 5')).toBeInTheDocument();

      // Não deve exibir expira em
      expect(screen.queryByText('Expira em:')).toBeNull();
    });

    it('não exibe última viagem se pertencer a outro usuário', () => {
      const mockUsuarioVisitante = {
        id: 'visitante-novo-123',
        nome: 'Viajante Convidado',
        e_visitante: true,
      };

      const mockTelemetriaComOutroUsuario = {
        total_roteiros_sistema: 14,
        ultima_requisicao: {
          rota: 'Teresina ➔ Parnaíba',
          tempo_total_ms: 1200,
          user_id: 'google-outro-usuario-456',
        },
      };

      render(
        <TelemetriaCard
          telemetria={mockTelemetriaComOutroUsuario}
          apiStatus={{ online: true }}
          usuario={mockUsuarioVisitante}
          sessaoInfo={{ tempoInicio: Date.now(), tempoTotalSegundos: 0, tempoRestanteSegundos: 7200 }}
          totalViagens={0}
        />
      );

      // Não deve renderizar a última viagem de outro usuário
      expect(screen.queryByText(/Última Viagem/i)).toBeNull();
    });

    it('renderiza alerta de latência externa sem acusar o servidor quando a lentidão decorre de APIs remotas', () => {
      const mockUsuario = {
        id: 'usuario-1',
        nome: 'Instrutor',
        e_visitante: false,
      };

      const mockTelemetria = {
        total_roteiros_sistema: 10,
        gargalos_detectados: [
          'Latência de APIs Externas (Rede): Tempo total de 7709.4ms decorreu de consultas externas à internet (100% em trânsito/nuvem).',
          'API que mais demorou: Google Gemini (IA) levou 6050.0ms (78% do tempo total — síntese de roteiro generativo na nuvem).',
          'Servidor FastAPI Saudável: Processamento interno concluído em apenas 9.4ms (sem sobrecarga de CPU ou memória local).',
        ],
        diagnostico_gargalo: {
          origem: 'api_externa',
          titulo: 'Aviso de Latência em APIs Externas (Rede)',
          api_mais_lenta: {
            nome: 'Google Gemini (IA)',
            tempo_ms: 6050.0,
            porcentagem: 78.5,
          },
          servidor_saudavel: true,
        },
        ultima_requisicao: {
          rota: 'Piripiri ➔ Belo Horizonte',
          tempo_total_ms: 7709,
          user_id: 'usuario-1',
          etapas_ms: {
            geocodificacao_ms: 350,
            servicos_concorrentes_ms: 7350,
            clima_ms: 210,
            roteamento_ms: 1450,
            ia_gemini_ms: 6050,
            servidor_processamento_ms: 9,
          },
        },
      };

      render(
        <TelemetriaCard
          telemetria={mockTelemetria}
          apiStatus={{ online: true }}
          usuario={mockUsuario}
          sessaoInfo={{ tempoInicio: Date.now(), tempoTotalSegundos: 100 }}
          totalViagens={1}
        />
      );

      // Deve exibir o título de latência externa e não acusar gargalo de servidor
      expect(screen.getByText('Aviso de Latência em APIs Externas (Rede)')).toBeInTheDocument();
      expect(screen.queryByText('Aviso de Gargalo no Servidor')).toBeNull();

      // Deve informar a API mais demorada
      expect(screen.getByText(/Google Gemini \(IA\) levou 6050.0ms/)).toBeInTheDocument();

      // Deve informar que o servidor está saudável
      expect(screen.getByText(/Servidor FastAPI Saudável/)).toBeInTheDocument();

      // Detalhamento de APIs deve estar visível
      expect(screen.getByText(/6050ms/)).toBeInTheDocument();
    });

    it('renderiza Aviso de Gargalo no Servidor quando há sobrecarga genuína interna no backend', () => {
      const mockUsuario = { id: 'usuario-2', nome: 'Instrutor', e_visitante: false };
      const mockTelemetria = {
        total_roteiros_sistema: 10,
        gargalos_detectados: [
          'Gargalo no Servidor: Processamento interno do backend levou 1500.0ms (acima do limiar esperado de 500ms).',
        ],
        diagnostico_gargalo: {
          origem: 'servidor',
          titulo: 'Aviso de Gargalo no Servidor',
          servidor_saudavel: false,
        },
      };

      render(
        <TelemetriaCard
          telemetria={mockTelemetria}
          apiStatus={{ online: true }}
          usuario={mockUsuario}
          sessaoInfo={{ tempoInicio: Date.now(), tempoTotalSegundos: 100 }}
          totalViagens={1}
        />
      );

      expect(screen.getByText('Aviso de Gargalo no Servidor')).toBeInTheDocument();
      expect(screen.getByText(/Gargalo no Servidor:/)).toBeInTheDocument();
    });
  });
});
