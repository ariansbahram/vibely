import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from spotipy.exceptions import SpotifyException

from app.routes.auth import router as auth_router
from app.routes.features import router as audio_features_router
from app.routes.playlists import router as playlists_router
from app.routes.recommendations import router as recommendations_router
from app.routes.search import router as search_router
from app.routes.user import router as user_router
from app.services.spotify_auth import FRONTEND_URL


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the song dataset and build its caches in the background, so the
    # server starts right away and the first search isn't slow.
    from app.services.entity_detection import get_artist_index
    from app.services.music_lookup import get_title_index
    from app.services.recommender import warm_up

    threading.Thread(
        target=lambda: (
            warm_up(),
            get_artist_index(),
            get_title_index(),
        ),
        daemon=True,
    ).start()

    yield


app = FastAPI(
    lifespan=lifespan,
    title="Vibely API",
    description="Backend API for Vibely",
    version="1.0.0",
)


@app.exception_handler(SpotifyException)
async def handle_spotify_error(request: Request, exc: SpotifyException):
    if exc.http_status in (401, 403):
        return JSONResponse(
            status_code=401,
            content={
                "detail": "Spotify authentication is invalid or expired. Please log in again."
            },
        )

    if exc.http_status == 404:
        return JSONResponse(
            status_code=404,
            content={
                "detail": "One or more Spotify tracks are unavailable."
            },
        )

    if exc.http_status == 429:
        return JSONResponse(
            status_code=429,
            content={
                "detail": "Spotify is receiving too many requests. Please try again shortly."
            },
        )

    return JSONResponse(
        status_code=502,
        content={
            "detail": "Spotify could not complete the request. Please try again."
        },
    )


# The frontend runs on a different port, so CORS must allow that origin.
# allow_credentials lets the Spotify login cookie be sent with requests.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth_router)
app.include_router(user_router)
app.include_router(search_router)
app.include_router(audio_features_router)
app.include_router(recommendations_router)
app.include_router(playlists_router)


@app.get("/")
def root():
    return {"message": "Welcome to Vibely!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}