# chouflyAd frontend: the pages built by Vite, served by nginx, which also passes the API and the media files on to
# the backend. Built from this folder, plus nginx's settings from deploy/nginx/ as the build context named "nginx"
# (docker-compose.yml: additional_contexts). Without compose:
#   docker build --build-context nginx=deploy/nginx frontend

# 1. build
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# 2. serve (nginx running as a normal user, on port 8080)
FROM nginxinc/nginx-unprivileged:1.29-alpine
# TRUSTED_PROXY: the only address whose X-Forwarded-For nginx believes (Caddy's, set in docker-compose.yml).
# 127.0.0.1 by default: nobody outside this container, so nginx uses the address of each connection.
ENV BACKEND_ADDR=backend:8000 \
    TRUSTED_PROXY=127.0.0.1 \
    NGINX_ENVSUBST_FILTER=^(BACKEND_ADDR|TRUSTED_PROXY)$
COPY --from=nginx nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=nginx proxy.inc headers.inc /etc/nginx/conf.d/
COPY --from=build /src/dist /usr/share/nginx/html

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD wget -q --spider http://127.0.0.1:8080/ || exit 1
