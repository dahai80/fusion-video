# fusion-video studio worker — sandboxed job execution.
#
# Why a container: the site job queue accepts anonymous submissions, and the
# worker feeds those strings into an agent CLI and an LLM-code renderer. The
# container is the blast-radius boundary: a malicious queued job cannot reach
# the operator's home directory, SSH keys, or worker credentials beyond what
# is explicitly mounted.
#
# Build:  docker build -f docker/worker/Dockerfile -t fusion-video-worker .
# Run:    see docker/worker/docker-compose.yml
FROM python:3.12-slim

ARG TARGETARCH
ARG FUSION_CODE_VERSION=0.8.111

# Runtime deps: ffmpeg (render/merge), git (fusion-media delivery),
# pango/cairo (manim text and camera), curl (fusion-code download).
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg git ca-certificates curl \
        gcc g++ pkg-config \
        libgl1-mesa-dev libegl1-mesa-dev libglx-mesa0 libegl1 libgl1 \
        libpango-1.0-0 libpangocairo-1.0-0 libcairo2 libglib2.0-0 \
        libcairo2-dev libpango1.0-dev \
    && rm -rf /var/lib/apt/lists/*

# fusion-code CLI (linux build) for marketing jobs.
RUN case "$TARGETARCH" in \
        amd64) fc_arch=x64 ;; \
        arm64) fc_arch=arm64 ;; \
        *) echo "unsupported arch $TARGETARCH" >&2; exit 1 ;; \
    esac \
    && curl -fsSL "https://github.com/dahai80/fusion-code/releases/download/v${FUSION_CODE_VERSION}/fusion-code-${FUSION_CODE_VERSION}-linux-${fc_arch}.tar.gz" \
       | tar -xz -C /usr/local/bin \
    && mv /usr/local/bin/fusion-code-linux-${fc_arch} /usr/local/bin/fusion-code \
    && chmod +x /usr/local/bin/fusion-code

# Python pipeline deps (manim etc.).
COPY src/requirements.txt /opt/fusion-video/src/requirements.txt
RUN pip install --no-cache-dir --timeout 120 --retries 5 \
        -i https://mirrors.aliyun.com/pypi/simple/ \
        -r /opt/fusion-video/src/requirements.txt

# Pipeline code + worker script. No secrets are baked in.
COPY src/ /opt/fusion-video/src/
COPY prompts/ /opt/fusion-video/prompts/
COPY scripts/local-worker.sh /opt/fusion-video/scripts/local-worker.sh
COPY skills/ /opt/fusion-video/skills/

# Non-root runtime user. The job workspace lives in the user's home.
RUN useradd -m -u 10001 worker \
    && mkdir -p /home/worker/.fusion-video-jobs \
    && chown -R worker:worker /opt/fusion-video /home/worker
USER worker
WORKDIR /opt/fusion-video
ENV HOME=/home/worker \
    WORKROOT=/home/worker/.fusion-video-jobs

# Mount points (compose): site sqlite ledger, fusion-media clone.
# FUSION_SITE_DB / FUSION_MEDIA_DIR point at the mounts.
# local-worker.sh is bash (herestrings); debian /bin/sh is dash.
ENTRYPOINT ["bash", "scripts/local-worker.sh"]
