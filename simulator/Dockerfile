FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.5 /uv /usr/local/bin/uv

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 SIMULATOR_DB=/data/simulator.sqlite3

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache

COPY . .

RUN useradd --system app && mkdir /data && chown app /data
USER app
VOLUME /data

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
