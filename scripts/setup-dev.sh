#!/usr/bin/env bash

# Spraply Development Setup Script
# This script helps set up the development environment

set -e

# Colors for output
COLOR_RESET='\033[0m'
COLOR_GREEN='\033[0;32m'
COLOR_YELLOW='\033[0;33m'
COLOR_RED='\033[0;31m'
COLOR_BLUE='\033[0;34m'

print_color() {
    printf "%b\n" "$1"
}

# Project root
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

print_color "${COLOR_BLUE}Spraply Development Setup${COLOR_RESET}"
printf "\n"

# Check prerequisites
print_color "${COLOR_BLUE}Checking prerequisites...${COLOR_RESET}"

PYTHON_CMD=""

# Check Python 3.13
if command -v python3.13 &> /dev/null; then
    PYTHON_CMD="python3.13"
elif command -v python3 &> /dev/null; then
    PYTHON_CMD="python3"
elif command -v python &> /dev/null; then
    PYTHON_CMD="python"
fi

if [ -n "$PYTHON_CMD" ]; then
    PYTHON_VERSION=$($PYTHON_CMD --version)
    print_color "${COLOR_GREEN}OK${COLOR_RESET} $PYTHON_VERSION"
else
    print_color "${COLOR_RED}ERROR${COLOR_RESET} Python 3.13+ not found. Please install Python 3.13."
    exit 1
fi

# Check Node.js
if command -v node &> /dev/null; then
    NODE_VERSION=$(node --version)
    print_color "${COLOR_GREEN}OK${COLOR_RESET} Node.js $NODE_VERSION"
else
    print_color "${COLOR_RED}ERROR${COLOR_RESET} Node.js not found. Please install Node.js 20+."
    exit 1
fi

# Check pnpm
if command -v pnpm &> /dev/null; then
    PNPM_VERSION=$(pnpm --version)
    print_color "${COLOR_GREEN}OK${COLOR_RESET} pnpm $PNPM_VERSION"
else
    print_color "${COLOR_YELLOW}WARN${COLOR_RESET} pnpm not found. Installing..."
    corepack enable
    corepack prepare pnpm@latest --activate
fi

# Check Docker
if command -v docker &> /dev/null; then
    DOCKER_VERSION=$(docker --version)
    print_color "${COLOR_GREEN}OK${COLOR_RESET} $DOCKER_VERSION"
else
    print_color "${COLOR_YELLOW}WARN${COLOR_RESET} Docker not found. Docker is required for local development services."
fi

printf "\n"

# Setup backend
print_color "${COLOR_BLUE}Setting up FastAPI backend...${COLOR_RESET}"
cd "$PROJECT_ROOT/backend"

# Create .env from .env.example if it doesn't exist
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
        print_color "${COLOR_GREEN}OK${COLOR_RESET} Created .env from .env.example"
    else
        print_color "${COLOR_YELLOW}WARN${COLOR_RESET} .env.example not found. You may need to create .env manually."
    fi
else
    print_color "${COLOR_GREEN}OK${COLOR_RESET} .env file already exists"
fi

print_color "${COLOR_BLUE}Installing backend dependencies...${COLOR_RESET}"
"$PYTHON_CMD" -m pip install -e .

print_color "${COLOR_GREEN}OK${COLOR_RESET} FastAPI backend setup complete!"
printf "\n"

# Setup frontend
print_color "${COLOR_BLUE}Setting up frontend...${COLOR_RESET}"
cd "$PROJECT_ROOT/frontend"

# Create .env from .env.example if it doesn't exist
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
        print_color "${COLOR_GREEN}OK${COLOR_RESET} Created .env from .env.example"
    else
        print_color "${COLOR_YELLOW}WARN${COLOR_RESET} .env.example not found. You may need to create .env manually."
    fi
else
    print_color "${COLOR_GREEN}OK${COLOR_RESET} .env file already exists"
fi

# Install dependencies
print_color "${COLOR_BLUE}Installing frontend dependencies...${COLOR_RESET}"
pnpm install

print_color "${COLOR_GREEN}OK${COLOR_RESET} Frontend setup complete!"
printf "\n"

# Setup Docker services
print_color "${COLOR_BLUE}Setting up Docker services...${COLOR_RESET}"
cd "$PROJECT_ROOT/docker"

# Create .env.local from .env.example if it doesn't exist
if [ ! -f .env.local ]; then
    if [ -f .env.example ]; then
        cp .env.example .env.local
        print_color "${COLOR_GREEN}OK${COLOR_RESET} Created .env.local from .env.example"
    else
        print_color "${COLOR_YELLOW}WARN${COLOR_RESET} .env.example not found. You may need to create .env.local manually."
    fi
else
    print_color "${COLOR_GREEN}OK${COLOR_RESET} .env.local file already exists"
fi

printf "\n"
print_color "${COLOR_GREEN}Development environment setup complete!${COLOR_RESET}"
printf "\n"
print_color "${COLOR_BLUE}Next steps:${COLOR_RESET}"
printf "\n"
printf "%s\n" "1. Start Docker services (PostgreSQL, Redis, MinIO, Mailpit):"
print_color "   ${COLOR_YELLOW}cd docker && docker compose -f docker-compose.local.yml up -d${COLOR_RESET}"
printf "\n"
printf "%s\n" "2. Run database migrations:"
print_color "   ${COLOR_YELLOW}cd backend && alembic upgrade head${COLOR_RESET}"
printf "\n"
printf "%s\n" "3. Start the backend development server:"
print_color "   ${COLOR_YELLOW}cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000${COLOR_RESET}"
printf "\n"
printf "%s\n" "4. Start the frontend development server (in another terminal):"
print_color "   ${COLOR_YELLOW}cd frontend && pnpm run dev${COLOR_RESET}"
printf "\n"
print_color "${COLOR_BLUE}Access points:${COLOR_RESET}"
printf "%s\n" "  - Frontend: http://localhost:5173"
printf "%s\n" "  - Backend API: http://localhost:8000/api"
printf "%s\n" "  - API Documentation: http://localhost:8000/api/schema/swagger-ui/"
printf "%s\n" "  - MinIO Console: http://localhost:9001"
printf "%s\n" "  - Mailpit (Email Testing): http://localhost:8025"
printf "\n"

