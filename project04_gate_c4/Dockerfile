FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && curl -fsSL -o /usr/local/bin/opa https://openpolicyagent.org/downloads/v1.10.1/opa_linux_amd64_static \
 && chmod 755 /usr/local/bin/opa \
 && apt-get purge -y curl \
 && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements-live.txt ./
RUN pip install --no-cache-dir -r requirements.txt
ARG ENABLE_CREWAI=false
RUN if [ "$ENABLE_CREWAI" = "true" ]; then pip install --no-cache-dir -r requirements-live.txt; fi
COPY common/ ./common/
COPY crews/ ./crews/
COPY workflows/ ./workflows/
COPY fixtures/ ./fixtures/
COPY policies/ ./policies/
COPY trust/ ./trust/
COPY entrypoint.py ./entrypoint.py
RUN useradd -r -u 10001 runner && chown -R runner:runner /srv && chmod 1777 /tmp
USER root
ENTRYPOINT ["python", "/srv/entrypoint.py"]
CMD ["python", "-m", "workflows.pg_cli", "inspect", "--incident-id", "eb5e6a8c-e025-4515-90be-24130246a9e7"]
