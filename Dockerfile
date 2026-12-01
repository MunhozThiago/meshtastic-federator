FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .
RUN useradd --create-home --uid 10001 federator && mkdir -p /data /config && chown -R federator:federator /data /config
USER federator
CMD ["python", "-m", "federator", "--config", "/config/config.yaml"]
