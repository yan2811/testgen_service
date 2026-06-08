from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    return {"status": "healthy"}


@router.get("/api/v1/health")
async def health_check_v1():
    return {"status": "healthy", "version": "0.1.0"}
