ARG BASE_IMAGE=local/isoai-sbx-base:scaffold
FROM ${BASE_IMAGE}
USER root
ARG OPENCODE_MAJOR
COPY install.sh /tmp/install-opencode.sh
RUN HOME=/tmp/isoai-opencode-install /bin/bash /tmp/install-opencode.sh "$OPENCODE_MAJOR" \
    && rm -rf /tmp/isoai-opencode-install /tmp/install-opencode.sh
COPY files/fragments/10-opencode.json /opt/isoai/opencode/fragments.d/10-opencode.json
COPY files/opencode-base.json /opt/isoai/opencode/base.json
COPY --chmod=0755 files/launch-opencode files/assemble-opencode.mjs /opt/isoai/runtime/
RUN ln -s /opt/isoai/runtime/launch-opencode /opt/isoai/bin/opencode
COPY --chmod=0755 files/import-sbx-oauth.sh /opt/isoai/opencode/import-sbx-oauth
USER agent
RUN mkdir -p "$HOME/.local/share/opencode"
ENTRYPOINT ["/opt/isoai/bin/opencode"]
CMD []
