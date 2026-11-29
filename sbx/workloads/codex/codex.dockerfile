ARG BASE_IMAGE=local/isoai-sbx-base:scaffold
FROM ${BASE_IMAGE}
USER root
COPY install.sh /tmp/install-codex.sh
RUN bash /tmp/install-codex.sh && rm /tmp/install-codex.sh
USER agent
RUN mkdir -p "$HOME/.codex" && codex --version
COPY --chown=agent:agent config.toml /home/agent/.codex/config.toml
ENTRYPOINT ["/opt/isoai/bin/launch-with-skills", ".agents/skills", "/usr/local/bin/codex"]
CMD []
