ARG NODE_IMAGE=node:22-bookworm-slim
FROM ${NODE_IMAGE}

WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY server.mjs ./

ENV PORT=4095
ENV PATH="/app/node_modules/.bin:${PATH}"
EXPOSE 4095
CMD ["node", "server.mjs"]
