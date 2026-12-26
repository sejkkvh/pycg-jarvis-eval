# Self-contained Linux reproduction container for PyCG v1, JARVIS, and PyCG v2.0.0
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONHASHSEED=0 \
    PYCG_V2_BIN=/opt/pycg-v2/pycg

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl git unzip software-properties-common \
    python3.12 python3.12-venv python3-pip \
    && add-apt-repository -y ppa:deadsnakes/ppa \
    && apt-get update && apt-get install -y --no-install-recommends \
    python3.9 python3.9-distutils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# Install Python plotting & process monitoring dependencies
COPY requirements.txt /workspace/requirements.txt
RUN python3.12 -m pip install --no-cache-dir --break-system-packages -r /workspace/requirements.txt

# Fetch pinned upstream tools & benchmarks:
#  - JARVIS artifact pinned to commit 8871b86494a1aec0095686ffa543994a7361af88
#  - PyCG v2.0.0 repo pinned to tag v2.0.0 (a159b6d8) + native Linux x86_64 release binary
RUN mkdir -p /workspace/upstream/JARVIS /opt/pycg-v2 \
    && git -C /workspace/upstream/JARVIS init \
    && git -C /workspace/upstream/JARVIS remote add origin https://github.com/pythonJaRvis/pythonJaRvis.github.io.git \
    && git -C /workspace/upstream/JARVIS fetch --depth 1 origin 8871b86494a1aec0095686ffa543994a7361af88 \
    && git -C /workspace/upstream/JARVIS checkout FETCH_HEAD \
    && git clone --depth 1 --branch v2.0.0 https://github.com/vitsalis/PyCG.git /workspace/upstream/PyCG-v2 \
    && curl -fSL https://github.com/vitsalis/PyCG/releases/download/v2.0.0/archive-x86_64-unknown-linux-gnu.zip -o /tmp/pycg-v2.zip \
    && unzip -q /tmp/pycg-v2.zip -d /tmp/pycg-v2-outer \
    && unzip -q /tmp/pycg-v2-outer/*.zip -d /opt/pycg-v2 \
    && mv /opt/pycg-v2/pycg-*/pycg /opt/pycg-v2/pycg \
    && chmod +x /opt/pycg-v2/pycg \
    && rm -rf /tmp/pycg-v2.zip /tmp/pycg-v2-outer

COPY scripts/ /workspace/scripts/
COPY benchmarks/ /workspace/benchmarks/
COPY run_all.py run_all.sh Makefile /workspace/
RUN chmod +x /workspace/run_all.sh && mkdir -p /workspace/results /workspace/paper/figures /workspace/paper/tables

CMD ["python3.12", "run_all.py"]
