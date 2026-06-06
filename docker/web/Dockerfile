# DataBuddy-BI Web · Next.js dev
# Sprint 1 Task 1.6

FROM node:22-alpine

WORKDIR /app

# Install deps (will be replaced by volume mount in compose for hot-reload)
COPY frontend/package.json frontend/package-lock.json* ./frontend/
RUN cd frontend && npm install --no-audit --no-fund || npm install --no-audit --no-fund

ENV NODE_ENV=development
ENV NEXT_TELEMETRY_DISABLED=1
EXPOSE 3000

CMD ["sh", "-c", "cd frontend && npm run dev"]
