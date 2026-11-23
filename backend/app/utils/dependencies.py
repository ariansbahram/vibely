import spotipy

from fastapi import Cookie, HTTPException
from spotipy.exceptions import SpotifyOauthError

from app.services.spotify_auth import get_spotify_oauth
from app.services.token_store import delete_session, get_token, update_token


def get_spotify_client(vibely_session: str = Cookie(None)):
    token_info = get_token(vibely_session) if vibely_session else None

    if not token_info:
        raise HTTPException(
            status_code=401,
            detail="Not logged in to Spotify.",
        )

    spotify_oauth = get_spotify_oauth()

    # Refresh the Spotify access token if it has expired.
    if spotify_oauth.is_token_expired(token_info):
        try:
            refresh_token = token_info.get("refresh_token")

            # If there is no refresh token, the user must log in again.
            if not refresh_token:
                delete_session(vibely_session)
                raise HTTPException(
                    status_code=401,
                    detail="Spotify session expired. Please log in again.",
                )

            token_info = spotify_oauth.refresh_access_token(refresh_token)
            update_token(vibely_session, token_info)

        except SpotifyOauthError:
            # The refresh token itself may also be expired or invalid.
            delete_session(vibely_session)
            raise HTTPException(
                status_code=401,
                detail="Spotify session expired. Please log in again.",
            )

    access_token = token_info.get("access_token")

    if not access_token:
        delete_session(vibely_session)
        raise HTTPException(
            status_code=401,
            detail="Spotify authentication is invalid. Please log in again.",
        )

    return spotipy.Spotify(auth=access_token)


def get_optional_spotify_client(vibely_session: str = Cookie(None)):
    """Return the Spotify client if logged in, otherwise None."""
    if not vibely_session or not get_token(vibely_session):
        return None

    try:
        return get_spotify_client(vibely_session)
    except HTTPException:
        # Optional Spotify functionality should not break recommendations
        # if the user's session is no longer valid.
        return None