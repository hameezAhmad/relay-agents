FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY data ./data
COPY evals ./evals
RUN pip install --no-cache-dir . && useradd --create-home relay \
    && mkdir -p workspace/output workspace/traces && chown -R relay /app
USER relay
ENTRYPOINT ["relay-agents"]
CMD ["demo", "--auto-deny"]
