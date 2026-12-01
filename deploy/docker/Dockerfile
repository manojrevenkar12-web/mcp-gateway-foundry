# Gateway image: the gateway and the demo estate. The lab and the simulated world are not installed.
FROM python:3.12-slim AS build
WORKDIR /src
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install . \
 && rm -rf /install/lib/python3.12/site-packages/mcpgw/lab /install/lib/python3.12/site-packages/mcpgw/world

FROM python:3.12-slim
RUN useradd --uid 10001 --create-home mcpgw
COPY --from=build /install /usr/local
COPY config/gateway.yaml /app/config/gateway.yaml
COPY templates /app/templates
ENV MCPGW_CONFIG=/app/config MCPGW_TEMPLATES=/app/templates MCPGW_HOST=0.0.0.0 MCPGW_PORT=8710 PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8710
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8710/health')"
CMD ["python", "-c", "from mcpgw.serve import main; main()"]
