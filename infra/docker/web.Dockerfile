FROM node:22-slim
WORKDIR /app
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web ./
EXPOSE 3000
CMD ["npm", "run", "dev", "--", "-H", "0.0.0.0", "-p", "3000"]
