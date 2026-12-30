BASE_IMAGE := braydens/agentic-base:latest
GAMEDEV_IMAGE := braydens/agentic-gamedev:latest

.PHONY: help build build-base rebuild rebuild-base pull push install containers sbx-list sbx-refresh test test-sbx test-ssh-docker smoke-gamedev

help: ## Show available commands
	@awk -F ':.*## ' '/^[a-z-]+:.*## / {printf "  make %-18s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

build: build-base ## Build base, then gamedev (linux/amd64)
	docker build --platform=linux/amd64 -f agentic-gamedev.dockerfile -t $(GAMEDEV_IMAGE) .

build-base: ## Build only the base image
	docker build -f agentic-base.dockerfile -t $(BASE_IMAGE) .

# Use the freshly built local base; --pull here would fetch the published tag.
rebuild: rebuild-base ## Rebuild both images without the layer cache
	docker build --no-cache --platform=linux/amd64 -f agentic-gamedev.dockerfile -t $(GAMEDEV_IMAGE) .

rebuild-base: ## Pull the latest Node parent and rebuild base without the layer cache
	docker build --pull --no-cache -f agentic-base.dockerfile -t $(BASE_IMAGE) .

pull: ## Pull the published base image
	docker pull $(BASE_IMAGE)

push: ## Publish the base image to Docker Hub
	docker push $(BASE_IMAGE)

install: ## Install isoai and its helpers in ~/.local/bin
	./scripts/install-isoai

containers: ## List running and stopped isoai containers
	docker ps -a --filter 'name=isolated-ai-'

sbx-list: ## List remembered sandboxes across workspaces
	./scripts/isoai sbx list

sbx-refresh: ## Refresh tools for future sandbox builds
	./scripts/isoai sbx refresh

test: ## Run offline image installer, launcher and SSH relay checks
	python3 scripts/tests/test-image-installers.py
	bash scripts/tests/test-isoai.sh
	python3 scripts/tests/test-isoai-ssh-agent.py

test-sbx: ## Run offline SBX launcher checks (requires python3-yaml)
	/usr/bin/python3 scripts/tests/test-isoai-sbx.py

test-ssh-docker: ## Check SSH forwarding with a local Docker image
	python3 scripts/tests/test-isoai-ssh-docker.py

smoke-gamedev: ## Check the local gamedev image (requires NuGet access)
	docker run --rm -i $(GAMEDEV_IMAGE) bash -s < scripts/tests/smoke-gamedev.sh
