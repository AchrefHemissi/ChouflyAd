# chouflyAd frontend: the pages built by Vite, served by nginx (nginx.conf), which also passes the API and the
# media files on to the backend. Built from this folder (docker-compose.yml: context ./frontend).

# 1. build
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# 2. serve (nginx running as a normal user, on port 8080)
FROM nginxinc/nginx-unprivileged:1.29-alpine
ENV BACKEND_ADDR=backend:8000 \
    NGINX_ENVSUBST_FILTER=^BACKEND_
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY proxy.inc headers.inc /etc/nginx/conf.d/
COPY --from=build /src/dist /usr/share/nginx/html

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD wget -q --spider http://127.0.0.1:8080/ || exit 1
