FROM node:24-bookworm-slim AS client
WORKDIR /client
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/index.html web/tsconfig.json web/vite.config.ts ./
COPY web/src/ src/
COPY web/public/ public/
RUN npm run build

FROM python:3.11-slim-bookworm AS package
WORKDIR /build
COPY pyproject.toml README.md LICENSE ./
COPY src/pokernight/ src/pokernight/
RUN python -m pip wheel --no-cache-dir --wheel-dir /wheels ".[live]"

FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=10000 POKERNIGHT_SECURE_COOKIES=1
WORKDIR /app
RUN --mount=type=bind,from=package,source=/wheels,target=/wheels \
    python -m pip install --no-index --find-links=/wheels "pokernight[live]" && python -m pip check
COPY --from=client /client/dist web/dist
USER 10001:10001
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn pokernight.api.main:app --host 0.0.0.0 --port \"$PORT\" --no-access-log --no-server-header"]
