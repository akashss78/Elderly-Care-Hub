# Workspace

## Overview

pnpm workspace monorepo using TypeScript. Each package manages its own dependencies.

## Stack

- **Monorepo tool**: pnpm workspaces
- **Node.js version**: 24
- **Package manager**: pnpm
- **TypeScript version**: 5.9
- **API framework**: Express 5
- **Database**: PostgreSQL + Drizzle ORM
- **Validation**: Zod (`zod/v4`), `drizzle-zod`
- **API codegen**: Orval (from OpenAPI spec)
- **Build**: esbuild (CJS bundle)

## ElderCare AI Application

A full-stack AI-powered elderly care web app built with **Python Flask** (backend) and pure **HTML/CSS/JavaScript** (frontend).

### Location
All Flask app files are in `/home/runner/workspace/elderly-care-app/`

### Structure
```
elderly-care-app/
├── app.py                 # Flask backend with ML models + API endpoints
├── templates/
│   └── index.html         # Elder-friendly UI
├── static/
│   ├── style.css          # Responsive CSS with large text, high contrast
│   └── app.js             # Voice assistant + fetch API calls
└── data/
    ├── mood_data.csv       # 60-row training dataset for mood detection
    └── health_data.csv     # 50-row training dataset for health risk
```

### Features
1. **Mood Detection** — TF-IDF + Logistic Regression (scikit-learn), `/predict_mood` endpoint
2. **Health Prediction** — Random Forest classifier, `/predict_health` endpoint
3. **Real-Time Monitoring** — Rule-based alerts (HR > 120 → alert, SpO2 < 90 → emergency)
4. **Voice Assistant** — Browser SpeechRecognition + SpeechSynthesis
5. **Vital Monitoring** — Real-time vital sign display with color-coded status

### API Endpoints
- `GET /` — Main UI
- `POST /predict_mood` — Input: `{text}`, Returns: mood, confidence, emoji, suggestions
- `POST /predict_health` — Input: vitals + medical history, Returns: risk_level, alerts, suggestions
- `POST /monitor_vitals` — Input: `{heart_rate, spo2}`, Returns: alerts, status

### Python Dependencies
- flask, flask-cors
- scikit-learn (TF-IDF, Logistic Regression, Random Forest)
- pandas, numpy

### Artifact
- Served via the `artifacts/eldercare-app` artifact at preview path `/`
- Port: 20920

## Key Commands

- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- `pnpm --filter @workspace/api-server run dev` — run API server locally

See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.
