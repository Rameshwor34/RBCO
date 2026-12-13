FROM python:3.12.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /opt/rbco

RUN python -m pip install --no-cache-dir "setuptools==75.8.0" "numpy==2.5.5" \
    && groupadd --system --gid 10001 rbco \
    && useradd --system --uid 10001 --gid rbco --home-dir /nonexistent rbco \
    && mkdir --parents /results \
    && chown rbco:rbco /results

COPY pyproject.toml README.md ./
COPY src ./src

RUN python -m pip install --no-cache-dir --no-deps --no-build-isolation . \
    && python -m pip check

ARG RBCO_REVISION=unavailable
ENV RBCO_REVISION=${RBCO_REVISION}
LABEL org.opencontainers.image.revision=${RBCO_REVISION}

USER 10001:10001
EXPOSE 8765
VOLUME ["/results"]
CMD ["rbco", "serve", "--results", "/results", "--host", "0.0.0.0", "--port", "8765"]
