FROM node:22-alpine AS tools
RUN npm install --prefix /tools esbuild@0.28.1 --no-audit --no-fund

FROM python:3.12-alpine AS builder
RUN apk add --no-cache ffmpeg
WORKDIR /work
COPY --from=tools /tools/node_modules/esbuild/bin/esbuild /usr/local/bin/esbuild
COPY game.part* /archive/
COPY hosting/browser/ ./
RUN python build.py /archive /site /usr/local/bin/esbuild

FROM nginx:alpine
ENV PORT=10000
COPY hosting/browser/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=builder /site/ /srv/naiwa/
