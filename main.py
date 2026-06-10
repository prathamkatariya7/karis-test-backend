"""
K-ARIS Test Backend — Main Application
FastAPI server with REST API, WebSocket, CORS, and admin dashboard.
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.websockets import WebSocketState

import config
from auth import decode_token_safe
from database import init_db
from seed_data import seed_database
from simulator import get_simulator

# Routers
from routers.auth_router import router as auth_router
from routers.vehicle_router import router as vehicle_router
from routers.alert_router import router as alert_router
from routers.fault_router import router as fault_router
from routers.trip_router import router as trip_router
from routers.control_router import router as control_router
from routers.achievement_router import router as achievement_router
from routers.admin_router import router as admin_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("karis-backend")


# ── Lifespan ──────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("🚀 K-ARIS Test Backend starting...")
    seed_database()
    await init_db()

    # Start simulator broadcast loop
    sim = get_simulator()
    broadcast_task = asyncio.create_task(sim.broadcast_loop())
    logger.info(f"✅ Server ready on http://0.0.0.0:{config.PORT}")
    logger.info(f"📊 Admin Dashboard: http://localhost:{config.PORT}/admin/")
    logger.info(f"📖 API Docs: http://localhost:{config.PORT}/docs")

    yield

    # Shutdown
    broadcast_task.cancel()
    try:
        await broadcast_task
    except asyncio.CancelledError:
        pass
    logger.info("🛑 Server stopped.")


# ── FastAPI App ───────────────────────────────────────────────────────

app = FastAPI(
    title="K-ARIS Test Backend",
    description="Complete backend for testing the K-ARIS Android app",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow all origins for testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Register routers
app.include_router(auth_router)
app.include_router(vehicle_router)
app.include_router(alert_router)
app.include_router(fault_router)
app.include_router(trip_router)
app.include_router(control_router)
app.include_router(achievement_router)
app.include_router(admin_router)


# ── WebSocket Endpoint ───────────────────────────────────────────────

@app.websocket("/ws/vehicle/{vcu_id}/")
async def websocket_endpoint(
    websocket: WebSocket,
    vcu_id: str,
    token: str = Query(default=""),
):
    """
    WebSocket endpoint for real-time vehicle telemetry.
    URL: ws://host:8000/ws/vehicle/{VCU_ID}/?token={access_token}
    """
    # Validate token
    if token:
        payload = decode_token_safe(token)
        if payload is None:
            await websocket.close(code=4001, reason="Invalid token")
            return
    # Accept even without token for easy testing
    await websocket.accept()
    logger.info(f"🔗 WebSocket connected: vcu_id={vcu_id}")

    sim = get_simulator()
    sim.register_client(websocket)

    try:
        # Send initial cache immediately
        initial = sim.build_initial_cache()
        await websocket.send_text(initial)
        logger.info(f"📦 Initial cache sent to {vcu_id}")

        # Keep connection alive — listen for client messages (ping/pong)
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=60)
                # Client might send ping or control messages — we just acknowledge
                logger.debug(f"📩 WS received from client: {data[:100]}")
            except asyncio.TimeoutError:
                # Send a ping to keep alive
                if websocket.client_state == WebSocketState.CONNECTED:
                    try:
                        await websocket.send_text('{"type":"ping"}')
                    except Exception:
                        break
    except WebSocketDisconnect:
        logger.info(f"🔌 WebSocket disconnected: vcu_id={vcu_id}")
    except Exception as e:
        logger.error(f"❌ WebSocket error: {e}")
    finally:
        sim.remove_client(websocket)


# ── Health Check ──────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    sim = get_simulator()
    return {
        "status": "ok",
        "mode": sim.mode,
        "connected_clients": sim.connected_clients_count,
        "uptime": sim.state.get("uptime", 0),
    }


# ── Run ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=config.HOST,
        port=config.PORT,
        reload=False,
        log_level="info",
    )
