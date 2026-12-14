FROM ghcr.io/astral-sh/uv:bookworm-slim@sha256:22334efe746f1b69217d455049b484d7b8cacfb2d5f42555580b62415a98e0a3

RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*

ENV UV_PYTHON_INSTALL_DIR=/opt/python UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock .python-version README.md MANIFEST.in ./
COPY AIceWatch ./AIceWatch
RUN uv sync --frozen --no-dev
COPY assets/weights ./assets/weights
COPY assets/demo ./assets/demo

RUN useradd --create-home --uid 1000 aicewatch && mkdir /workspace && chown aicewatch:aicewatch /workspace
USER aicewatch

ENV AICEWATCH_DATA=/workspace AICEWATCH_DB=/workspace/aicewatch.db PATH="/app/.venv/bin:$PATH"
VOLUME /workspace
EXPOSE 8000
CMD ["aicewatch", "--host", "0.0.0.0"]
