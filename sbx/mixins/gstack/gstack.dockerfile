ARG BASE_IMAGE=local/isoai-sbx-base:scaffold
FROM ${BASE_IMAGE} AS install
USER root
WORKDIR /opt/isoai/mixins/gstack
COPY skills-lock.json /tmp/gstack-lock.json
RUN git init -q && git remote add origin "$(jq -er .source /tmp/gstack-lock.json)" \
    && git fetch --depth 1 origin "$(jq -er .commit /tmp/gstack-lock.json)" \
    && git checkout --detach FETCH_HEAD && test "$(git rev-parse HEAD)" = "$(jq -er .commit /tmp/gstack-lock.json)" \
    && bun install --production --frozen-lockfile && bun run build
FROM scratch
# Upstream's per-host setup writes generated skill files into its checkout.
COPY --from=install --chown=1000:1000 /opt/isoai/mixins/gstack/ /opt/isoai/mixins/gstack/
COPY --chmod=0755 register.sh /opt/isoai/bin/register-gstack
