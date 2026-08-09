ARG NODE_IMAGE=node:22-bookworm-slim
FROM ${NODE_IMAGE}

WORKDIR /app
COPY package*.json ./
# Prefer a mainland npm mirror during container builds; callers can override.
ARG NPM_REGISTRY=https://registry.npmmirror.com
RUN npm ci --omit=dev --no-audit --no-fund --registry "${NPM_REGISTRY}" \
    && ln -s /app/node_modules/opencode-linux-x64-baseline/bin/opencode /usr/local/bin/opencode
COPY server.mjs ./

RUN chown -R node:node /app

ENV PORT=4095
EXPOSE 4095
USER node
CMD ["node", "server.mjs"]
