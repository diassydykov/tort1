# syntax=docker/dockerfile:1

FROM golang:1.22-alpine AS builder

WORKDIR /build

RUN apk add --no-cache ca-certificates tzdata

COPY go.mod ./
COPY main.go ./
COPY static/ static/

RUN CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -ldflags="-s -w" -o server .

FROM alpine:3.20

LABEL org.opencontainers.image.title="dockerize" \
      org.opencontainers.image.description="42 dockerize — Go HTTP server in Docker" \
      org.opencontainers.image.vendor="dockerize" \
      org.opencontainers.image.version="1.0" \
      org.opencontainers.image.source="https://github.com/42school/dockerize"

RUN apk add --no-cache ca-certificates tzdata wget \
    && addgroup -S app \
    && adduser -S app -G app

WORKDIR /app

COPY --from=builder /build/server ./server
COPY --from=builder /build/static ./static

USER app

ENV PORT=8080
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/health || exit 1

ENTRYPOINT ["./server"]
