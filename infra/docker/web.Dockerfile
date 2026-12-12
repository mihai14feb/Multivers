FROM node:22-slim
WORKDIR /app/apps/web
COPY apps/web/package*.json ./
RUN npm ci
COPY packages/contracts /app/packages/contracts
COPY apps/web ./
EXPOSE 3000
CMD ["npm", "run", "dev", "--", "-H", "0.0.0.0", "-p", "3000"]
