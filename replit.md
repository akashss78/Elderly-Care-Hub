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

A full-stack AI-powered elderly care web app with **dual portals** (Patient + Guardian), built with **Python Flask** backend and **HTML/CSS/JavaScript** frontend.

### Location
All Flask app files are in `/home/runner/workspace/elderly-care-app/`

### Structure
```
elderly-care-app/
├── app.py                   # Flask backend — ML models, Twilio SMS, API endpoints
├── templates/
│   ├── index.html           # Portal selection home page
│   ├── patient.html         # Patient Portal (voice, mood, health, monitoring)
│   └── guardian.html        # Guardian Portal (live dashboard, auto-refresh 3s)
├── static/
│   ├── style.css            # Full CSS for all portals (elder-friendly, large text)
│   ├── app.js               # Patient portal JS (voice, mood, health, monitoring)
│   └── guardian.js          # Guardian portal JS (auto-refresh, live vitals display)
└── data/
    ├── mood_data.csv         # 60-row training dataset for mood detection
    └── health_data.csv       # 50-row training dataset for health risk
```

### Features
1. **Dual Portals** — Portal selection home, Patient Portal, Guardian Portal
2. **Mood Detection** — TF-IDF + Logistic Regression, `/predict_mood` endpoint
3. **Health Prediction** — Random Forest classifier, `/predict_health` endpoint
4. **Real-Time Monitoring** — Rule-based alerts (HR > 120 → alert, SpO2 < 90 → emergency)
5. **Voice Assistant** — Browser SpeechRecognition + SpeechSynthesis
6. **Twilio SMS** — Emergency + high-risk alerts sent to caregiver phone
7. **Guardian Dashboard** — Auto-refreshes every 3s via `/get_data` endpoint
8. **Smart Suggestions** — Cross-feature engine combining mood + health + vitals
9. **Alert History Log** — In-memory store (max 100 alerts) with SMS status

### API Endpoints
- `GET /`               — Portal selection home
- `GET /patient`        — Patient Portal
- `GET /guardian`       — Guardian Portal
- `GET /get_data`       — Latest patient data for Guardian auto-refresh
- `POST /predict_mood`  — Input: `{text}`, Returns: mood, confidence, emoji, suggestions
- `POST /predict_health`— Input: vitals + medical history, Returns: risk_level, alerts, suggestions, actions
- `POST /monitor_vitals`— Input: `{heart_rate, spo2}`, Returns: alerts, status
- `GET /alert_history`  — Returns all logged alerts with timestamps
- `POST /clear_history` — Clears alert history
- `GET /sms_status`     — Returns Twilio SMS configuration status

### Environment Secrets Required
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `CAREGIVER_PHONE`
- `SESSION_SECRET`

### Python Dependencies
- flask, flask-cors, twilio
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
