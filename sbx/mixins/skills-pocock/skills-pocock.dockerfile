ARG BASE_IMAGE=local/isoai-sbx-base:scaffold
FROM ${BASE_IMAGE} AS install
USER root
WORKDIR /tmp/skill-pack
COPY skills-lock.json ./
RUN DISABLE_TELEMETRY=1 /opt/isoai/bin/tooling-npm exec --yes --package=skills@1 -- skills install --agent opencode --frozen-lockfile
FROM scratch
COPY --from=install /tmp/skill-pack/.agents/skills/ /opt/isoai/mixins/skills-pocock/
COPY files/fragments/51-skills-pocock.json /opt/isoai/opencode/fragments.d/51-skills-pocock.json
COPY skills/ /opt/isoai/mixins/skills-pocock/
