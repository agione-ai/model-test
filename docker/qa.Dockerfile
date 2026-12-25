ARG QA_BASE_IMAGE=python:3.12-slim-bookworm
FROM ${QA_BASE_IMAGE}
WORKDIR /qa
COPY scripts/aggregate-fixtures/qa/requirements.txt ./requirements.txt
RUN python3 -m pip install --no-cache-dir -r requirements.txt
COPY scripts/aggregate-fixtures ./
COPY scripts/static-latency ./static-latency
COPY src/main/resources/db/migration ./test-support/migration
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["python3", "-m", "qa"]
