# from contextlib import asynccontextmanager
# from os.path import realpath

# import anyio
# from asgi_correlation_id import CorrelationIdMiddleware
# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from starlette.middleware.base import BaseHTTPMiddleware
# from starlette.staticfiles import StaticFiles

# from app.core.app_logging import setup_logging
# from app.core.correlation_middleware import RequestTrackingMiddleware
# from app.core.redis import redis_client
# from app.services.chat.prompts import set_prompt_engine
# from app.services.chat.prompts.prompt_engine import PromptEngine
# from app.services.data_source.kb_search_service import KnowledgeBaseAPIService

# logger = setup_logging(__name__)


# class SecurityHeadersMiddleware(BaseHTTPMiddleware):
#     """A middleware to add security headers to the response."""

#     async def dispatch(self, request, call_next):
#         """Add security headers to the response."""
#         response = await call_next(request)
#         response.headers["X-Content-Type-Options"] = "nosniff"
#         response.headers["X-Frame-Options"] = "DENY"
#         response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
#         response.headers["Content-Security-Policy"] = "default-src 'self'"
#         return response


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     """A context manager to set up and tear down the app."""
#     # Setup phase
#     # Set the thread limiter to 100 tokens, otherwise the default is 40
#     limiter = anyio.to_thread.current_default_thread_limiter()
#     limiter.total_tokens = 100
#     await redis_client.connect()  # Connect to Redis on startup
#     await redis_client.ping_pong_test()  # Perform a ping-pong test

#     # Initialize KB service
#     app.state.kb_service = await KnowledgeBaseAPIService.create()

#     # Initialize hydra based prompt engine
#     prompt_engine = PromptEngine()
#     set_prompt_engine(prompt_engine)

#     # Log what prompt configuration was loaded
#     config = prompt_engine.get_client_config()
#     logger.info(
#         f"Prompt engine initialized for tenant: {prompt_engine.tenant_id} | "
#         f"Company: {config.get('company_name', 'Unknown')} | "
#         f"Summary Language: {config.get('summary_language', 'Not set')}"
#     )

#     yield  # Control passes here after setup completes; app is ready to serve requests

#     # Teardown phase
#     if hasattr(app.state, "kb_service"):
#         await app.state.kb_service.close()

#     await redis_client.disconnect()  # Close Redis on shutdown
#     logger.info("Shutting down")


# def create_app() -> FastAPI:
#     """Create a FastAPI app instance."""
#     app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

#     app.add_middleware(SecurityHeadersMiddleware)

#     # Add our custom request tracking middleware that integrates with the correlation ID
#     # This middleware ensures our existing logging system works seamlessly with correlation IDs.
#     app.add_middleware(RequestTrackingMiddleware)

#     # This middleware:
#     # - Automatically detects X-Amzn-Trace-Id headers from AWS application load balancer
#     # - Re-uses AWS ALB X-Amzn-Trace-Id when present
#     # - Generates new correlation IDs for requests without them, by using a default UUID4 generator
#     # - Adds the correlation ID to response headers
#     #
#     # An example of the X-Amzn-Trace-Id header:
#     # "X-Amzn-Trace-Id: Root=1-67891233-abcdef012345678912345678"
#     # More info: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-request-tracing.html
#     app.add_middleware(
#         CorrelationIdMiddleware,
#         header_name="X-Amzn-Trace-Id",
#         update_request_header=True,
#         transformer=None,  # Use the ID as-is without modification
#         validator=None,  # No validation, allowing any string as a valid ID
#     )

#     # Set CORS as the outermost middleware
#     app.add_middleware(
#         CORSMiddleware,
#         allow_origins=["*"],
#         allow_credentials=True,
#         allow_methods=["GET", "POST"],
#         allow_headers=["Content-Type", "Authorization", "X-Amzn-Trace-Id"],
#     )

#     app.mount(
#         "/static",
#         StaticFiles(directory=realpath(f"{realpath(__file__)}/../../static")),
#         name="static",
#     )

#     return app
