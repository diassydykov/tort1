IMAGE_NAME ?= dockerize
IMAGE_TAG  ?= 1.0
CONTAINER  ?= dockerize-app
PORT       ?= 8080

.PHONY: build run stop logs gc test

build:
	docker build \
	  --label org.opencontainers.image.created="$$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
	  -t $(IMAGE_NAME):$(IMAGE_TAG) .

run: build
	docker run -d --rm \
	  --name $(CONTAINER) \
	  --label project=dockerize \
	  --label role=web \
	  -p $(PORT):8080 \
	  $(IMAGE_NAME):$(IMAGE_TAG)

stop:
	-docker stop $(CONTAINER)

logs:
	docker logs -f $(CONTAINER)

gc:
	./scripts/docker-gc.sh

test:
	go test ./...
