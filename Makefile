.PHONY: up down build logs ps migrate makemigrations test test-backend typecheck lint check superuser

COMPOSE := docker compose

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

build:
	$(COMPOSE) build

logs:
	$(COMPOSE) logs -f

ps:
	$(COMPOSE) ps

migrate:
	$(COMPOSE) exec backend python manage.py migrate

makemigrations:
	$(COMPOSE) exec backend python manage.py makemigrations

superuser:
	$(COMPOSE) exec backend python manage.py createsuperuser

test-backend:
	cd backend && pytest

test: test-backend

typecheck:
	cd frontend && npm run typecheck

lint:
	cd frontend && npm run build

check: test-backend typecheck
