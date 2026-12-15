FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
LABEL author="Sedia"

WORKDIR /laundoh

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

COPY . .
RUN uv sync --locked

ENV PATH="/laundoh/.venv/bin:$PATH"


ENV PYTHONPATH=/laundoh

EXPOSE 8000

# Add entrypoint script to handle migrations and app start
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

# Use the entrypoint script to run the application
ENTRYPOINT ["entrypoint.sh"]

# # Run the app
CMD ["fastapi", "run", "--host", "0.0.0.0", "--port", "8000", "app/main.py"]
