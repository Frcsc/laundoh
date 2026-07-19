#!/bin/bash
set -e

# Run Alembic migrations
echo "Running Alembic migrations..."
alembic upgrade head

# Execute the main application
exec "$@"
