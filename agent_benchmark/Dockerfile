FROM ghcr.io/ggml-org/llama.cpp@sha256:11db9939fa0e13f9710791550f6f1b9601ebb9a4c70d63b6aae828d69bb82e6f
COPY worker.py /opt/agent/worker.py
USER 65534:65534
ENTRYPOINT ["/usr/bin/python3", "-I", "-u", "/opt/agent/worker.py"]
