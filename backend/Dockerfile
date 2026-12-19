FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.10.12 /uv /bin/uv
WORKDIR /strata/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --extra postgres --extra otlp --no-cache
COPY backend/app app
COPY reports /strata/reports
RUN useradd --system strata && mkdir /state && chown strata /state
USER strata
ENV DATABASE_URL=sqlite:////state/strata.db
CMD [".venv/bin/uvicorn","--factory","app.api.gateway:create_app","--host","0.0.0.0"]
