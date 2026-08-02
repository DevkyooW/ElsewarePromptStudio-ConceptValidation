ARG NODE_IMAGE=node:22-bookworm-slim
FROM ${NODE_IMAGE}

WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev --no-audit --no-fund \
    && ln -s /app/node_modules/opencode-linux-x64-baseline/bin/opencode /usr/local/bin/opencode
COPY server.mjs ./

ENV PORT=4095
EXPOSE 4095
CMD ["node", "server.mjs"]
