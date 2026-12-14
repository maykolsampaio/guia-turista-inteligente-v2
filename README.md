# Guia do Turista Inteligente - Solução Completa (FastAPI + React)

Solução completa e de nível corporativo para a **Unidade II** do curso de Automação Web, APIs e IA com Python.

---

## 🏛️ Arquitetura do Projeto

```text
guia-turista-inteligente/completo/
├── backend/                  # API REST com FastAPI e Pydantic v2
│   ├── app/
│   │   ├── main.py           # Aplicação FastAPI, CORS, Favicon e Middlewares
│   │   ├── routers/          # Roteadores modulares (auth, roteiros, telemetria)
│   │   ├── schemas/          # Contratos de dados e validação Pydantic v2
│   │   └── services/         # Integrações assíncronas concorrentes (Open-Meteo, OSRM, Gemini)
│   ├── tests/                # Testes automatizados assíncronos (pytest)
│   └── requirements.txt
└── frontend/                 # Front-End SPA com React + Vite
    ├── src/
    │   ├── components/       # Componentes semânticos (Header, Form, Result, Histórico, Telemetria, Toast)
    │   ├── services/         # Camada de comunicação com a API (fetch com telemetria)
    │   ├── App.jsx           # Orquestração do estado e UI reativa
    │   └── index.css         # Design System semântico com Dark Mode e a11y
    ├── package.json
    └── vite.config.js
```

---

## ⚡ Como Executar

### 1. Iniciar o Servidor Backend (FastAPI na porta 8001)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```
- Swagger UI: [http://localhost:8001/docs](http://localhost:8001/docs)
- ReDoc: [http://localhost:8001/redoc](http://localhost:8001/redoc)

### 2. Iniciar a Aplicação Front-End (React + Vite na porta 5173)
Em uma nova aba do terminal:
```bash
cd frontend
npm install
npm run dev
```
- Acesse a interface web: [http://localhost:5173](http://localhost:5173)

---

## 🤖 Módulo Avançado de IA: Geração Dinâmica e Streaming SSE

O projeto integra inteligência artificial generativa com o **Google Gemini** através de uma arquitetura defensiva e responsiva:

1. **Streaming em Tempo Real (SSE - Server-Sent Events)**:
   - Endpoint `POST /api/v1/roteiros/stream-guia` operando com `StreamingResponse(media_type="text/event-stream")`.
   - Streaming token a token no frontend via `fetch` assíncrono com `ReadableStreamDefaultReader` e cursor pulsante de digitação em tempo real.
2. **Contextualização Climática em Tempo Real**:
   - Injeção das condições meteorológicas (temperatura, sensação térmica, chuva e vento) obtidas do Open-Meteo diretamente no prompt do Gemini, sugerindo atividades adaptadas à meteorologia do dia.
3. **Planejamento Multi-Dias Estruturado**:
   - Parametrização de 1 a 5 dias de estadia, subdividindo o itinerário em turnos organizados (Manhã, Tarde, Noite).
4. **5 Perfis Comportamentais de Viajante**:
   - *Cultural & Histórico*, *Gastronômico & Sabores Locais*, *Ecoturismo & Natureza*, *Família & Lazer*, e *Econômico & Mochileiro*.
5. **Fallback Progressivo e Resiliente**:
   - Mecanismo determinístico e assíncrono que assegura cadência realista mesmo em modo offline ou sem chave de API configurada.
