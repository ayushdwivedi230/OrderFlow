# Deployment and demo

Keep the existing Render blueprint and original storefront deployment configuration. The backend start command runs Alembic before Uvicorn. Configure DATABASE_URL, JWT_SECRET_KEY, CORS_ORIGINS, Redis settings (if workers enabled) and APP_ENV=production securely via deployment secrets. Set VITE_API_URL to the deployed HTTPS backend origin for the frontend build. Never commit credentials or run demo seeding against production.

For local PostgreSQL use the existing docker-compose or a local PostgreSQL DB, activate a venv, install requirements-dev.txt, then run alembic upgrade head. Start uvicorn backend.app.main:app --port 8000 and npm run dev in frontend. Build frontend using npm ci and npm run build. The new feature is under company workspace > Procurement.

Optional seed (local development only): set ORDERFLOW_CONFIRM_DEMO=YES and ORDERFLOW_DEMO_PASSWORD to a unique 12+ character password, then run python -m scripts.seed_procurement_demo from the project root. Accounts end @orderflow.demo.invalid. See terminal output for names (demo-buyer, demo-supplier, demo-checker, demo-lender-a, demo-lender-b). Passes through real service operations; rerun is safe when dataset exists. No fixed credentials are shipped.

Before deployment: review migrations, backup production database, check CI, verify release branch and current main SHA, deploy backend first, inspect /ready and OpenAPI, deploy frontend, check authentication and existing storefront smoke test. Render auto deploy is disabled in the current blueprint; repository push does not itself deploy. If a migration with financial records needs rollback, restore a controlled release backup rather than dropping tables.
