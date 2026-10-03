# syntax=docker/dockerfile:1
# Portal: Vite derlemesi → root olmayan nginx (docs/08 › Uygulama konteynerleri).
FROM node:24.21.0-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
COPY . .
# Müşteri uygulamalarının bağlandığı adres (başlangıç kılavuzu); derlemede gömülür
ARG VITE_PUBLIC_API_URL=http://api.localhost:8088/v1
ENV VITE_PUBLIC_API_URL=$VITE_PUBLIC_API_URL
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.31.6-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx-headers.conf /etc/nginx/hisar-headers.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
