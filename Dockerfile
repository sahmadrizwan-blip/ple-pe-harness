FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PLE_HARNESS2_OVERLAY_DIR=/opt/harness/src/harness2 \
    PLE_TMP_DIR=/tmp/ple_harness \
    PLE_MAX_TURNS=100 \
    PLE_MAX_VERIFY_RETRIES=4 \
    PLE_COMPACT_AT_TOKENS=140000 \
    PLE_MAX_OUTPUT_TOKENS=65536 \
    PLE_MAX_ACTIVE_IMAGES=5 \
    PLE_ENABLE_PROMPT_CACHE=1 \
    PLE_VERIFY_REQUIRED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl git \
      libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Match official PLE read-only container permissions (uid 1000)
RUN useradd -m -u 1000 harness && mkdir -p /opt/harness/src /opt/harness/venv /tmp/ple_harness \
    && chown -R 1000:1000 /opt/harness /tmp/ple_harness

WORKDIR /opt/harness/src
COPY --chown=1000:1000 requirements.txt requirements-pe.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements.txt -r requirements-pe.txt

COPY --chown=1000:1000 serve.py submission.yaml LICENSE README.md ./
COPY --chown=1000:1000 harness/ ./harness/
COPY --chown=1000:1000 harness2/ ./harness2/
COPY --chown=1000:1000 scripts/ ./scripts/

USER 1000
EXPOSE 8080
CMD ["python", "-u", "serve.py"]
