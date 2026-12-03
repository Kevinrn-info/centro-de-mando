# syntax=docker/dockerfile:1
# Etapa 1: compilar con Node (las dependencias se instalan sin scripts de instalación).
# Imágenes fijadas por digest (consultado 2026-12-03 con `docker buildx imagetools inspect <imagen>`):
# node 22.23.5 y nginx 1.28.2 (rama estable). Para actualizar: repetir el comando y cambiar el digest.
FROM node:22-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS build
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci --ignore-scripts
COPY . .
RUN npm run build

# Etapa 2: servir estáticos con nginx sin root.
FROM nginxinc/nginx-unprivileged:1.28-alpine@sha256:7377697a821c131a924a7105fafbe7414db4e9fcc77a6f08f776f33f141ec3f8
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8080/ >/dev/null || exit 1
