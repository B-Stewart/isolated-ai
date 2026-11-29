ARG BASE_IMAGE=local/isoai-sbx-base:scaffold
FROM ${BASE_IMAGE}
USER root
COPY install.sh /tmp/install-claude.sh
RUN bash /tmp/install-claude.sh && rm /tmp/install-claude.sh
USER agent
ENV DISABLE_AUTOUPDATER=1
RUN mkdir -p "$HOME/.claude" && claude --version
ENTRYPOINT ["/opt/isoai/bin/launch-with-skills", ".claude/skills", "/usr/local/bin/claude"]
CMD []
