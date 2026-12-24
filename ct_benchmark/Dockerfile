FROM python:3.11-slim-bookworm@sha256:239247b4474bd06f64928957080b8b3f0e6b889288c1d1c9cbe77ad489628254
# Checksums come from the Codex GitHub release and Claude Code release manifest.
# codex-code-mode-host is left out on purpose: Code Mode's exec tool cannot run without it.
ADD --checksum=sha256:4ed8e88d543f90fb5d695303f739f3ec50a515cf1d8cf04f6c24e3d5c9b7409c \
    https://github.com/openai/codex/releases/download/rust-v0.180.0/codex-aarch64-unknown-linux-musl.tar.gz /tmp/codex.tar.gz
ADD --checksum=sha256:24c6673a7169401174a57bda888e38ed27fa0d8823b6214db9c90d907b285754 --chmod=755 \
    https://downloads.claude.ai/claude-code-releases/2.1.357/linux-arm64/claude /usr/local/bin/claude
RUN tar -xzf /tmp/codex.tar.gz -C /tmp \
    && install -m 755 /tmp/codex-aarch64-unknown-linux-musl /usr/local/bin/codex \
    && rm -rf /tmp/codex*
COPY agent.py proxy.py mock.py /opt/ct/
USER 65534:65534
ENTRYPOINT ["/usr/local/bin/python3", "-I", "-u"]
CMD ["/opt/ct/agent.py"]
