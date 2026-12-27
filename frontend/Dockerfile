# Fleetwatch web image: build the React app, serve it with nginx as a non-root user.
FROM node:20-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# nginx-unprivileged runs as uid 101 and listens on 8080 (no root, no port < 1024).
FROM nginxinc/nginx-unprivileged:1.29-alpine
USER root
# Pick up Alpine security fixes released after the base image was built (Trivy).
RUN apk upgrade --no-cache
USER 101
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY security-headers.conf /etc/nginx/security-headers.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1
