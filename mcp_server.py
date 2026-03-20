from fastapi import FastAPI
from fastapi.responses import JSONResponse
from app import app as ebook_app

mcp_app = FastAPI(
    title="Ebook MCP Server",
    description="Model Context Protocol gateway for ebook download service.",
    version="0.1.0",
)

# Mount the existing ebook service under /api
mcp_app.mount("/api", ebook_app)


@mcp_app.get("/mcp/health")
async def health_check():
    """Health endpoint for MCP orchestration checks."""
    return {"status": "ok", "service": "ebook-mcp"}


@mcp_app.get("/mcp/manifest")
async def mcp_manifest():
    """Return an MCP-like manifest describing available endpoint.

    This is a simple custom manifest for demonstration.
    """
    return JSONResponse(
        {
            "mcp_version": "1.0",
            "name": "ebook_downloader",
            "description": "REST API service to manage and download ebooks via MCP gateway.",
            "endpoints": [
                {"path": "/api/ebooks", "docs": "/api/docs", "methods": ["GET"]},
                {"path": "/api/ebooks/{ebook_id}/download", "methods": ["GET"]},
                {"path": "/api/ebooks/upload", "methods": ["POST"]},
            ],
            "health": "/mcp/health",
        }
    )


@mcp_app.get("/mcp/info")
async def mcp_info():
    return {
        "service": "ebook_downloader_mcp",
        "api_source": "/api",
        "documentation": "/api/docs",
    }
