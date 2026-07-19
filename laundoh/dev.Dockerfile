FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim
LABEL author="Sedia"

WORKDIR /laundoh

# COPY pyproject.toml /app/

# COPY uv.lock /app/

ADD . /laundoh

RUN uv sync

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

