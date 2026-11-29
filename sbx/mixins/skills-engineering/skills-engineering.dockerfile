ARG BASE_IMAGE=local/isoai-sbx-base:scaffold
FROM ${BASE_IMAGE} AS install
USER root
WORKDIR /tmp/skill-pack
COPY skills-lock.json ./
RUN . /opt/isoai/versions.env && DISABLE_TELEMETRY=1 /opt/isoai/bin/tooling-npm exec --yes --package="skills@$SKILLS_CLI_MAJOR" -- skills install --agent opencode --frozen-lockfile
FROM scratch
COPY --from=install /tmp/skill-pack/.agents/skills/ /opt/isoai/mixins/skills-engineering/
COPY files/fragments/51-skills-engineering.json /opt/isoai/opencode/fragments.d/51-skills-engineering.json
