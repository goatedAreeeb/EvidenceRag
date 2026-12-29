FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS base
WORKDIR /srv/evidence
ENV PYTHONPATH=/srv/evidence/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HF_HOME=/tmp/hf HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 \
    TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 \
    PIP_NO_CACHE_DIR=1 HOME=/tmp
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements-app.txt ./
RUN python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.16.0 && \
    python -m pip install -r requirements-app.txt awslambdaric==4.2.3 && python -m pip check
COPY data/manifests/ data/manifests/
COPY configs/ configs/
COPY src/ src/

FROM base AS index
RUN python -m evidencerag fetch && python -m evidencerag.assets && python -m evidencerag.index.dense

FROM base AS runtime
COPY --from=index /srv/evidence/data/raw/ data/raw/
COPY --from=index /srv/evidence/artifacts/ artifacts/
COPY infra/container_smoke.py ./
COPY web/src/ web/src/
COPY experiments/retrieval-development.json experiments/retrieval-held-out.json experiments/v2-audit.json experiments/
COPY experiments/verification-held-out.json experiments/decision-audit.json experiments/
RUN chmod -R a+rX /srv/evidence
USER 10001:10001
ENTRYPOINT ["python","-m","awslambdaric"]
CMD ["evidencerag.api.private.handler"]
