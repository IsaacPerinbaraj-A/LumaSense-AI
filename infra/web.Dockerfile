# ---------------------------------------------------------------------------
# LumaSense AI — the SLP web application.
#
#   docker build -f infra/web.Dockerfile -t lumasense-web .
#
# Build context is the REPOSITORY ROOT: the app imports @lumasense/shared from
# packages/shared/typescript.
#
# Three stages so the runtime image carries a traced server rather than a
# node_modules tree. `output: 'standalone'` in next.config.mjs is what makes
# that possible.
# ---------------------------------------------------------------------------

FROM node:22.20.0-bookworm-slim AS deps

WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

# Lockfile first: a source change must not reinstall the dependency tree.
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/shared/typescript/package.json packages/shared/typescript/
RUN npm ci


# ---------------------------------------------------------------------------
FROM node:22.20.0-bookworm-slim AS build

WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

# npm workspaces hoist to the root node_modules; there is no per-workspace
# tree to copy.
COPY --from=deps /app/node_modules node_modules
COPY . .

# NEXT_PUBLIC_* values are inlined at build time, not read at runtime. That is a
# Next.js property, not a choice: an image built in mock mode stays in mock mode
# however the container is configured. Compose passes these as build args, and
# docs/RUNBOOK.md says so where an operator will read it.
ARG NEXT_PUBLIC_API_MODE=real
ARG NEXT_PUBLIC_API_BASE_URL=/api/v1
ARG NEXT_PUBLIC_DEFAULT_LOCALE=en
ENV NEXT_PUBLIC_API_MODE=${NEXT_PUBLIC_API_MODE} \
    NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL} \
    NEXT_PUBLIC_DEFAULT_LOCALE=${NEXT_PUBLIC_DEFAULT_LOCALE}

RUN npm run build --workspace apps/web


# ---------------------------------------------------------------------------
FROM node:22.20.0-bookworm-slim AS runtime

WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

# node:*-slim already ships a `node` user at uid 1000. Using it rather than
# creating another keeps file ownership legible to anyone inspecting the image.
USER node

COPY --from=build --chown=node:node /app/apps/web/.next/standalone ./
COPY --from=build --chown=node:node /app/apps/web/.next/static ./apps/web/.next/static
COPY --from=build --chown=node:node /app/apps/web/public ./apps/web/public

EXPOSE 3000

CMD ["node", "apps/web/server.js"]
