ARG BASE_IMAGE=local/isoai-sbx-base:scaffold
FROM ${BASE_IMAGE} AS install
USER root
COPY install.sh /tmp/install.sh
RUN /bin/bash /tmp/install.sh && rm /tmp/install.sh
WORKDIR /tmp/skill-pack
COPY skills-lock.json ./
RUN DISABLE_TELEMETRY=1 /opt/isoai/bin/tooling-npm exec --yes --package=skills@1 -- skills install --agent opencode --frozen-lockfile
FROM scratch
COPY --from=install /tmp/skill-pack/.agents/skills/ /opt/isoai/mixins/skills-browser/
COPY files/fragments/50-skills-browser.json /opt/isoai/opencode/fragments.d/50-skills-browser.json
COPY --from=install /opt/isoai/mixins/browser/ /opt/isoai/mixins/browser/
COPY --from=install /opt/isoai/mixins/browser/bin/agent-browser /opt/isoai/bin/agent-browser
