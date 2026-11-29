ARG BASE_IMAGE=local/isoai-sbx-base:scaffold
FROM ${BASE_IMAGE}
USER root
COPY install.sh /tmp/install-claude.sh
RUN bash /tmp/install-claude.sh && rm /tmp/install-claude.sh
COPY --chmod=0755 launch-claude /usr/local/bin/claude
USER agent
ENV DISABLE_AUTOUPDATER=1
RUN mkdir -p "$HOME/.claude" && claude --version
ENTRYPOINT ["/usr/local/bin/claude"]
CMD []
