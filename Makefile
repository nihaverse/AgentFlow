# AgentFlow: development commands (S0 stage)
# Run all targets from the repository root.

.DEFAULT_GOAL := help

SERVICE ?=

.PHONY: help up down ps logs test lint format-check format check migrate

help: ## Show available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

# Docker Compose

up: ## Start all infrastructure services
	docker compose up -d --wait

down: ## Stop and remove containers (preserves volumes)
	docker compose down

ps: ## Show service status and health
	docker compose ps

logs: ## Follow service logs (optional: SERVICE=postgres)
	docker compose logs -f --tail=100 $(SERVICE)

# Code quality

test: ## Run tests
	uv run pytest

lint: ## Check lint errors
	uv run ruff check .

format-check: ## Check code formatting
	uv run ruff format --check .

format: ## Format code
	uv run ruff format .

# Django

check: ## Run Django system checks
	uv run python backend/config/manage.py check

migrate: ## Apply database migrations
	uv run python backend/config/manage.py migrate
