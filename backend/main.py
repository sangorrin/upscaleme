"""UpscaleMe Backend API"""
# pylint: disable=broad-exception-caught
import os
import time
import uuid
import hashlib
import json
from io import BytesIO
from pathlib import Path
from typing import Any, Union

from fastapi import FastAPI, File, UploadFile, Form
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from PIL import Image
import httpx
from dotenv import load_dotenv

from signature import generate_signature


# Load environment variables from .env file
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

# Load environment variables - temporary vars
TAMS_URL = os.getenv("TAMS_URL", "")
TAMS_APP_ID = os.getenv("TAMS_APP_ID", "")
PRIVATE_KEY_PEM = os.getenv("PRIVATE_KEY_PEM", "")

# Validate environment variables
if not TAMS_URL or not TAMS_APP_ID or not PRIVATE_KEY_PEM:
    raise ValueError(
        "Missing required environment variables: TAMS_URL, TAMS_APP_ID, PRIVATE_KEY_PEM"
    )

# In-memory job storage
jobs: dict[str, dict[str, Any]] = {}

# Upscaler Workflow Template Configuration
UPSCALER_TEMPLATE_ID = "949976992252475227"
NODE_ID_IMAGE = "10"  # Input image node
NODE_ID_UPSCALE_RATIO = "22"  # Upscale ratio selection (1=2x, 2=4x)
NODE_ID_FILENAME_PREFIX = "17"  # Output filename prefix

# Initialize FastAPI
app = FastAPI(
    title="UpscaleMe API",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)


def cleanup_expired_jobs():
    """Remove jobs older than 1 hour"""
    current_time = time.time()
    expired_jobs = [
        job_id for job_id, data in jobs.items()
        if current_time - data["timestamp"] > 3600  # 1 hour
    ]
    for job_id in expired_jobs:
        del jobs[job_id]
    return len(expired_jobs)


def validate_image(file_bytes: bytes) -> tuple[bool, Union[str, dict[str, int]]]:
    """
    Validate image format, size, and dimensions.

    Returns:
        (True, {"width": int, "height": int}) if valid
        (False, "error message") if invalid
    """
    # Check file size (increased to 10MB for upscaling)
    if len(file_bytes) > 10 * 1024 * 1024:
        return False, "File size must be under 10 MB"

    try:
        img = Image.open(BytesIO(file_bytes))

        # Check format
        if img.format not in ['JPEG', 'PNG', 'WEBP']:
            return False, "Only JPG, PNG, and WebP formats allowed"

        # Check dimensions (lower resolution for upscaling input)
        width, height = img.size
        if width > 2048 or height > 2048:
            return False, "Input image dimensions must be under 2048×2048px"

        if width < 64 or height < 64:
            return False, "Input image too small (minimum 64x64px)"

        return True, {"width": width, "height": height}
    except Exception as e:
        return False, f"Invalid image file: {str(e)}"


@app.post("/api/upload")
async def upload_image(
    file: UploadFile = File(...),
    upscale_ratio: str = Form("1")  # "1" for 2x, "2" for 4x
):
    """
    Upload an image and create an upscaling job.

    Args:
        file: Image file to upscale
        upscale_ratio: "1" for 2x upscaling, "2" for 4x upscaling

    Returns:
        {"status": "success", "job_id": "uuid"} or
        {"status": "error", "message": "error description"}
    """
    try:
        # Read file content
        file_bytes = await file.read()

        # Validate image
        is_valid, result = validate_image(file_bytes)
        if not is_valid:
            return {"status": "error", "message": result}

        # Type narrowing: result is dict here
        assert isinstance(result, dict)
        img_info: dict[str, int] = result

        # Cleanup expired jobs
        cleanup_expired_jobs()

        # Step 1: Request signed upload URL from TAMS
        async with httpx.AsyncClient(timeout=30.0) as client:
            upload_url_path = "/v1/resource/image"
            upload_body = json.dumps({"expireSec": 3600}, separators=(',', ':'))
            auth_header = generate_signature(
                "POST",
                upload_url_path,
                upload_body,
                TAMS_APP_ID,
                PRIVATE_KEY_PEM
            )

            response = await client.post(
                f"{TAMS_URL}{upload_url_path}",
                json={"expireSec": 3600},
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": auth_header
                }
            )

            if response.status_code != 200:
                return {
                    "status": "error",
                    "message": f"Failed to get upload URL: {response.text}"
                }

            upload_data = response.json()
            resource_id = upload_data["resourceId"]
            put_url = upload_data["putUrl"]
            put_headers = upload_data.get("headers", {})

            # Step 2: Upload image to the signed URL
            put_response = await client.put(
                put_url,
                content=file_bytes,
                headers=put_headers,
                timeout=60.0
            )

            if put_response.status_code not in [200, 204]:
                return {
                    "status": "error",
                    "message": f"Failed to upload image: {put_response.text}"
                }

            print("\n=== Step 3: Creating workflow template job ===")
            # Step 3: Create workflow template job for upscaling
            job_request_id = hashlib.md5(str(int(time.time())).encode()).hexdigest()
            job_data = {
                "requestId": job_request_id,
                "templateId": UPSCALER_TEMPLATE_ID,
                "fields": {
                    "fieldAttrs": [
                        {
                            "nodeId": NODE_ID_IMAGE,
                            "fieldName": "image",
                            "fieldValue": resource_id
                        },
                        {
                            "nodeId": NODE_ID_UPSCALE_RATIO,
                            "fieldName": "select",
                            "fieldValue": upscale_ratio
                        },
                        {
                            "nodeId": NODE_ID_FILENAME_PREFIX,
                            "fieldName": "filename_prefix",
                            "fieldValue": "upscaled"
                        }
                    ]
                }
            }

            job_path = "/v1/jobs/workflow/template"
            job_body = json.dumps(job_data, separators=(',', ':'))
            job_auth_header = generate_signature(
                "POST",
                job_path,
                job_body,
                TAMS_APP_ID,
                PRIVATE_KEY_PEM
            )

            job_response = await client.post(
                f"{TAMS_URL}{job_path}",
                json=job_data,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": job_auth_header
                }
            )

            if job_response.status_code != 200:
                return {
                    "status": "error",
                    "message": f"Failed to create job: {job_response.text}"
                }

            job_result = job_response.json()
            tams_job_id = job_result["job"]["id"]

            # Generate internal job ID
            internal_job_id = str(uuid.uuid4())

            # Store job mapping
            jobs[internal_job_id] = {
                "tams_job_id": tams_job_id,
                "timestamp": time.time()
            }

            return {
                "status": "success",
                "job_id": internal_job_id
            }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}"
        }


@app.get("/api/status/{job_id}")
async def get_status(job_id: str):
    """
    Get the status of a conversion job.

    Returns:
        {"status": "success", "job_status": "...", "progress": 0-100, "message": "..."} or
        {"status": "error", "message": "..."}
    """
    try:
        # Check if job exists
        if job_id not in jobs:
            return {"status": "error", "message": "Job not found"}

        tams_job_id = jobs[job_id]["tams_job_id"]

        # Fetch job status from TAMS
        async with httpx.AsyncClient(timeout=30.0) as client:
            job_path = f"/v1/jobs/{tams_job_id}"
            auth_header = generate_signature(
                "GET",
                job_path,
                "",
                TAMS_APP_ID,
                PRIVATE_KEY_PEM
            )

            response = await client.get(
                f"{TAMS_URL}{job_path}",
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": auth_header
                }
            )

            if response.status_code != 200:
                return {
                    "status": "error",
                    "message": f"Failed to get job status: {response.text}"
                }

            job_data = response.json()
            job = job_data["job"]
            status = job.get("status")

            # Map status to response
            progress = 0
            message = ""

            if status in ["SUBMITTED", "PENDING"]:
                progress = 0
                message = "Initializing..."
            elif status == "CREATED":
                progress = 5
                message = "Job created..."
            elif status == "WAITING":
                progress = 10
                if "waitingInfo" in job:
                    waiting_info = job["waitingInfo"]
                    queue_rank = waiting_info.get("queueRank", "?")
                    queue_len = waiting_info.get("queueLen", "?")
                    message = f"In queue: position {queue_rank}/{queue_len}"
                else:
                    message = "Waiting in queue..."
            elif status == "RUNNING":
                # Check for workflow progress
                if "runningInfo" in job:
                    running_info = job["runningInfo"]
                    if "workflowFinishItem" in running_info:
                        workflow_progress = running_info["workflowFinishItem"].get("progress", 50)
                        progress = workflow_progress
                        message = "Upscaling..."
                    elif "progress" in running_info:
                        progress = running_info["progress"]
                        message = "Upscaling..."
                    else:
                        progress = 50
                        message = "Upscaling..."
                else:
                    progress = 50
                    message = "Upscaling..."
            elif status == "SUCCESS":
                progress = 100
                message = "Completed!"
            elif status == "FAILED":
                progress = 0
                if "failedInfo" in job:
                    message = job["failedInfo"].get("reason", "Processing failed")
                else:
                    message = "Processing failed"
            else:
                progress = 0
                message = f"Status: {status}"

            return {
                "status": "success",
                "job_status": status,
                "progress": progress,
                "message": message
            }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}"
        }


@app.get("/api/download/{job_id}")
async def download_image(job_id: str):
    """
    Download the converted inked image.

    Returns:
        Image binary with Content-Type: image/png or
        {"status": "error", "message": "..."}
    """
    try:
        # Check if job exists
        if job_id not in jobs:
            return {"status": "error", "message": "Job not found"}

        tams_job_id = jobs[job_id]["tams_job_id"]

        # Fetch job status from TAMS
        async with httpx.AsyncClient(timeout=30.0) as client:
            job_path = f"/v1/jobs/{tams_job_id}"
            auth_header = generate_signature(
                "GET",
                job_path,
                "",
                TAMS_APP_ID,
                PRIVATE_KEY_PEM
            )

            response = await client.get(
                f"{TAMS_URL}{job_path}",
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Authorization": auth_header
                }
            )

            if response.status_code != 200:
                return {
                    "status": "error",
                    "message": f"Failed to get job status: {response.text}"
                }

            job_data = response.json()
            job = job_data["job"]
            status = job.get("status")

            # Check if job is complete
            if status != "SUCCESS":
                if status == "FAILED":
                    return {"status": "error", "message": "Job processing failed"}
                else:
                    return {"status": "error", "message": "Image not ready yet"}

            # Extract image URL
            if "successInfo" not in job or "images" not in job["successInfo"]:
                return {"status": "error", "message": "No image found in job result"}

            image_url = job["successInfo"]["images"][0]["url"]

            # Download image
            image_response = await client.get(image_url, timeout=60.0)

            if image_response.status_code != 200:
                return {
                    "status": "error",
                    "message": f"Failed to download image: {image_response.status_code}"
                }

            # Return image
            return Response(
                content=image_response.content,
                media_type="image/png",
                headers={
                    "Content-Disposition": 'attachment; filename="upscaled_image.png"'
                }
            )

    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}"
        }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok"}


# Mount static files for production (frontend build)
static_path = Path(__file__).parent.parent / "frontend" / "dist"
if static_path.exists():
    app.mount("/assets", StaticFiles(directory=str(static_path / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """Serve frontend for all non-API routes"""
        # If it's an API route, let FastAPI handle it
        if full_path.startswith("api/"):
            return {"error": "Not found"}

        # Try to serve the requested file
        file_path = static_path / full_path
        if file_path.is_file():
            return FileResponse(file_path)

        # Otherwise serve index.html (SPA)
        return FileResponse(static_path / "index.html")
