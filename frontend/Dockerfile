FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.ts vitest.config.ts tsconfig.json ./
COPY src ./src
COPY e2e ./e2e
COPY playwright.config.ts ./playwright.config.ts
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
