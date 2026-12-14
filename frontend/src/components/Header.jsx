import React, { useState, useEffect, useRef } from 'react';
import PropTypes from 'prop-types';
import { GOOGLE_CLIENT_ID } from '../config';

export default function Header({
  usuario,
  usuarioGoogleSalvo,
  theme,
  onToggleTheme,
  onGoogleSuccess,
  onLoginVisitante,
  onReativarGoogle,
  onLogout,
}) {
  const [menuAberto, setMenuAberto] = useState(false);
  const dropdownRef = useRef(null);
  const googleBtnContainerRef = useRef(null);

  // Fecha o pop-up ao clicar fora ou pressionar a tecla Escape
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setMenuAberto(false);
      }
    };
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setMenuAberto(false);
      }
    };
    if (menuAberto) {
      document.addEventListener('mousedown', handleClickOutside);
      document.addEventListener('keydown', handleKeyDown);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [menuAberto]);

  // Inicializa o Google Identity Services no pop-up quando o menu é aberto
  useEffect(() => {
    if (menuAberto && usuario?.e_visitante && window.google?.accounts?.id && googleBtnContainerRef.current) {
      try {
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: async (response) => {
            if (response.credential) {
              setMenuAberto(false);
              onGoogleSuccess({ credential: response.credential });
            }
          },
          auto_select: false,
          cancel_on_tap_outside: true,
        });

        googleBtnContainerRef.current.innerHTML = '';
        window.google.accounts.id.renderButton(googleBtnContainerRef.current, {
          theme: theme === 'dark' ? 'outline' : 'filled_blue',
          size: 'medium',
          type: 'standard',
          shape: 'pill',
          text: 'signin_with',
          logo_alignment: 'left',
          locale: 'pt-BR',
          width: 260,
        });
      } catch (err) {
        console.warn('Google GSI Header Init:', err);
      }
    }
  }, [usuario?.e_visitante, onGoogleSuccess, theme, menuAberto]);

  return (
    <header className="site-header">
      <nav className="nav-container" aria-label="Navegação Principal">
        <a href="#inicio" className="brand-wrapper">
          <div className="brand-flag-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="currentColor">
              <path d="M14.4 6L14 4H5v17h2v-7h5.6l.4 2h7V6h-5.6z" />
            </svg>
          </div>
          <div>
            <span className="brand-title">Guia do Turista Brasil</span>
            <p className="brand-subtitle">
              Consultor inteligente de viagens com rotas, clima e guia turístico gerado com Python e IA
            </p>
          </div>
        </a>

        <div className="nav-actions">
          {/* Botão de Alternância de Tema Claro / Escuro */}
          <button
            type="button"
            className="btn-theme-toggle"
            onClick={onToggleTheme}
            title={theme === 'dark' ? 'Mudar para Tema Claro' : 'Mudar para Tema Escuro'}
            aria-label={theme === 'dark' ? 'Ativar Modo Claro' : 'Ativar Modo Escuro'}
          >
            {theme === 'dark' ? '☀️' : '🌙'}
          </button>

          {/* Perfil & Menu Pop-up Unificado com Alternância de Modo */}
          <div className="user-profile-wrapper" ref={dropdownRef} style={{ position: 'relative' }}>
            <button
              id="btn-menu-usuario"
              type="button"
              className={`user-profile-badge user-profile-btn ${usuario?.e_visitante ? 'badge-visitante-ativo' : 'badge-google-ativo'}`}
              onClick={() => setMenuAberto((prev) => !prev)}
              aria-expanded={menuAberto}
              aria-haspopup="dialog"
              aria-controls="menu-usuario-dropdown"
              aria-label={
                usuario?.e_visitante
                  ? 'Modo Visitante: Clique para abrir menu de alternância para Google ou configurações'
                  : `Perfil de ${usuario?.nome || 'Usuário Google'}: Alternar modo ou gerenciar conta`
              }
            >
              {usuario?.e_visitante ? (
                <>
                  <span className="user-avatar-icon" aria-hidden="true">👤</span>
                  <span className="user-name">Convidado</span>
                  <span className="user-caret" aria-hidden="true">{menuAberto ? '▲' : '▼'}</span>
                </>
              ) : (
                <>
                  <img
                    src={
                      usuario?.foto ||
                      'https://ui-avatars.com/api/?name=Google+User&background=4285F4&color=fff'
                    }
                    alt=""
                    className="user-avatar"
                  />
                  <span className="user-name">{usuario?.nome?.split(' ')[0] || 'Usuário'}</span>
                  <span className="user-caret" aria-hidden="true">{menuAberto ? '▲' : '▼'}</span>
                </>
              )}
            </button>

            {/* Pop-up com Alternância de Modo Visitante e Conectar ao Usuário via Google */}
            {menuAberto && (
              <section
                id="menu-usuario-dropdown"
                className="user-dropdown-menu"
                role="dialog"
                aria-labelledby="btn-menu-usuario"
                aria-label="Gerenciamento de Conta e Alternância de Modo"
              >
                {/* 1. Identidade do Usuário Ativo */}
                <header className="user-dropdown-header">
                  {usuario?.e_visitante ? (
                    <div className="user-identity-card">
                      <div className="user-avatar-circle visitor-avatar" aria-hidden="true">
                        👤
                      </div>
                      <div className="user-identity-text">
                        <strong className="user-title">Modo Visitante</strong>
                        <span className="user-email-text">Sessão Temporária (2h)</span>
                        <span className="badge-visitante-pill">⏳ Dados Voláteis</span>
                      </div>
                    </div>
                  ) : (
                    <div className="user-identity-card">
                      <img
                        src={
                          usuario?.foto ||
                          'https://ui-avatars.com/api/?name=Google+User&background=4285F4&color=fff'
                        }
                        alt=""
                        className="user-avatar-circle google-avatar"
                      />
                      <div className="user-identity-text">
                        <strong className="user-title">{usuario?.nome}</strong>
                        <span className="user-email-text">{usuario?.email}</span>
                        <span className="badge-google-verified">🔒 Conta Google Conectada</span>
                      </div>
                    </div>
                  )}
                </header>

                <div className="dropdown-divider" />

                {/* 2. Alternância de Modo de Uso */}
                <div className="dropdown-section">
                  <span className="dropdown-section-label">Alternar Modo de Navegação</span>

                  {/* Bloco Modo Visitante */}
                  {usuario?.e_visitante ? (
                    <div className="mode-option mode-option--current" aria-current="true">
                      <div className="mode-option-left">
                        <span className="mode-icon" aria-hidden="true">👤</span>
                        <div>
                          <div className="mode-name">Modo Visitante</div>
                          <div className="mode-desc">Ativo agora • Sessão anônima temporária</div>
                        </div>
                      </div>
                      <span className="mode-check-badge">✓ Ativo</span>
                    </div>
                  ) : (
                    <button
                      type="button"
                      className="mode-option mode-option--clickable"
                      onClick={() => {
                        setMenuAberto(false);
                        onLoginVisitante();
                      }}
                      title="Alternar para Modo Visitante"
                    >
                      <div className="mode-option-left">
                        <span className="mode-icon" aria-hidden="true">👤</span>
                        <div>
                          <div className="mode-name">Alternar para Modo Visitante</div>
                          <div className="mode-desc">Navegação temporária sem vincular conta</div>
                        </div>
                      </div>
                      <span className="mode-arrow" aria-hidden="true">→</span>
                    </button>
                  )}

                  {/* Bloco Conectar via Google (exibido apenas quando em Modo Visitante) */}
                  {usuario?.e_visitante && (
                    <div className="google-connect-block">
                      {usuarioGoogleSalvo ? (
                        <button
                          type="button"
                          className="mode-option mode-option--clickable mode-option--resume"
                          onClick={() => {
                            setMenuAberto(false);
                            onReativarGoogle();
                          }}
                          title={`Conectar como ${usuarioGoogleSalvo.nome}`}
                        >
                          <div className="mode-option-left">
                            <img
                              src={
                                usuarioGoogleSalvo.foto ||
                                'https://ui-avatars.com/api/?name=Google+User&background=4285F4&color=fff'
                              }
                              alt=""
                              className="resume-avatar"
                            />
                            <div>
                              <div className="mode-name">
                                Conectar como {usuarioGoogleSalvo.nome.split(' ')[0]}
                              </div>
                              <div className="mode-desc">{usuarioGoogleSalvo.email}</div>
                            </div>
                          </div>
                          <span className="mode-arrow" aria-hidden="true">→</span>
                        </button>
                      ) : (
                        <div className="google-gsi-wrapper">
                          <div ref={googleBtnContainerRef} style={{ width: '100%', minHeight: '38px', display: 'flex', justifyContent: 'center' }} />
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* 3. Ações Adicionais de Conta */}
                {!usuario?.e_visitante && (
                  <>
                    <div className="dropdown-divider" />
                    <button
                      type="button"
                      className="dropdown-item item-danger"
                      onClick={() => {
                        setMenuAberto(false);
                        onLogout();
                      }}
                    >
                      <span aria-hidden="true">🚪</span>
                      <span>Sair da Conta Google</span>
                    </button>
                  </>
                )}
              </section>
            )}
          </div>
        </div>
      </nav>
    </header>
  );
}

Header.propTypes = {
  usuario: PropTypes.shape({
    id: PropTypes.string,
    nome: PropTypes.string,
    email: PropTypes.string,
    picture: PropTypes.string,
    tipo: PropTypes.string,
  }),
  usuarioGoogleSalvo: PropTypes.object,
  theme: PropTypes.oneOf(['light', 'dark']).isRequired,
  onToggleTheme: PropTypes.func.isRequired,
  onGoogleSuccess: PropTypes.func.isRequired,
  onLoginVisitante: PropTypes.func.isRequired,
  onReativarGoogle: PropTypes.func.isRequired,
  onLogout: PropTypes.func.isRequired,
};
