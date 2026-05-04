#!/usr/bin/env python3
"""
Tidal Playlist Creator
Create Tidal playlists from ListenBrainz history or custom track lists.
Rate-limit safe, bulk-ready.
"""

import sys
import time
import json
import argparse
from pathlib import Path

try:
    import tidalapi
    import requests
    TIDAL_AVAILABLE = True
except ImportError:
    TIDAL_AVAILABLE = False
    print("Error: tidalapi and requests required. Run: pip install tidalapi requests")
    sys.exit(1)

TIDAL_SESSION_FILE = Path.home() / ".hermes" / "tidal_session.json"


class PlaylistCreator:
    def __init__(self):
        self.session = None

    # ==================== TIDAL AUTH ====================

    def is_authenticated(self) -> bool:
        if not TIDAL_SESSION_FILE.exists():
            return False
        try:
            session = tidalapi.Session()
            session.load_session_from_file(TIDAL_SESSION_FILE)
            return session.check_login()
        except Exception:
            return False

    def start_auth(self) -> str:
        self.session = tidalapi.Session()
        login, future = self.session.login_oauth()
        self._auth_future = future
        return login.verification_uri_complete

    def complete_auth(self, timeout: int = 300) -> bool:
        if not hasattr(self, '_auth_future'):
            raise RuntimeError("start_auth() must be called first")
        try:
            self._auth_future.result(timeout=timeout)
            if self.session.check_login():
                self.session.save_session_to_file(TIDAL_SESSION_FILE)
                return True
        except Exception as e:
            print(f"Auth error: {e}")
        return False

    def _get_session(self):
        if self.session and self.session.check_login():
            return self.session
        if TIDAL_SESSION_FILE.exists():
            try:
                session = tidalapi.Session()
                session.load_session_from_file(TIDAL_SESSION_FILE)
                if session.check_login():
                    self.session = session
                    return session
            except Exception:
                pass
        return None

    # ==================== TIDAL OPERATIONS ====================

    def _get_playlist(self, name: str):
        session = self._get_session()
        if not session:
            return None
        for p in session.user.playlists():
            if p.name == name:
                return p
        return None

    def _create_playlist(self, name: str, description: str = ""):
        session = self._get_session()
        if not session:
            return None
        playlist = session.user.create_playlist(name, description)
        time.sleep(3)
        return playlist

    def _get_or_create_playlist(self, name: str, description: str = ""):
        existing = self._get_playlist(name)
        if existing:
            return existing
        return self._create_playlist(name, description)

    def _search_track(self, artist: str, title: str):
        session = self._get_session()
        if not session:
            return None
        query = f"{artist} {title}"
        try:
            results = session.search(query, models=[tidalapi.media.Track], limit=3)
            time.sleep(3)
            if results and results.get("tracks"):
                track = results["tracks"][0]
                return {
                    "id": track.id,
                    "name": track.name,
                    "artist": track.artist.name if hasattr(track.artist, 'name') else str(track.artist),
                    "album": track.album.name if hasattr(track, 'album') and hasattr(track.album, 'name') else "Unknown",
                }
        except Exception as e:
            print(f"  Search error for {artist} - {title}: {e}")
        return None

    def _get_existing_track_ids(self, playlist) -> set:
        try:
            return {t.id for t in playlist.tracks()}
        except Exception:
            return set()

    def _add_tracks(self, playlist, tracks: list, dry_run: bool = False) -> dict:
        existing_ids = self._get_existing_track_ids(playlist)
        added = 0
        skipped = 0
        failed = 0

        for track_data in tracks:
            artist = track_data.get("artist") or track_data.get("name", "")
            title = track_data.get("title") or track_data.get("track", "")

            track = self._search_track(artist, title)
            if not track:
                print(f"  ✗ Not found: {artist} — {title}")
                failed += 1
                continue

            if track["id"] in existing_ids:
                print(f"  ⊘ Already in playlist: {track['artist']} — {track['name']}")
                skipped += 1
                continue

            if dry_run:
                print(f"  → Would add: {track['artist']} — {track['name']}")
                added += 1
                continue

            try:
                playlist.add([track["id"]])
                existing_ids.add(track["id"])
                added += 1
                print(f"  ✓ Added: {track['artist']} — {track['name']}")
                time.sleep(3)
            except Exception as e:
                print(f"  ✗ Error adding {track['name']}: {e}")
                failed += 1

        return {"added": added, "skipped": skipped, "failed": failed}

    # ==================== LISTENBRAINZ ====================

    def _fetch_listenbrainz_top(self, user: str, count: int = 20) -> list:
        """Fetch top tracks from ListenBrainz."""
        try:
            url = f"https://api.listenbrainz.org/1/user/{user}/top-recordings?count={count}&range=all"
            response = requests.get(url, timeout=15)
            if response.status_code == 200:
                data = response.json()
                tracks = []
                for item in data.get("payload", {}).get("top_recordings", []):
                    recording = item.get("recording_mbid", {})
                    tracks.append({
                        "artist": item.get("artist_name", "Unknown"),
                        "title": item.get("track_name", "Unknown")
                    })
                return tracks
            else:
                print(f"ListenBrainz API error: {response.status_code}")
        except Exception as e:
            print(f"ListenBrainz error: {e}")
        return []

    def _fetch_listenbrainz_recent(self, user: str, count: int = 20) -> list:
        """Fetch recent listens from ListenBrainz."""
        try:
            url = f"https://api.listenbrainz.org/1/user/{user}/recents?limit={count}"
            response = requests.get(url, timeout=15)
            if response.status_code == 200:
                data = response.json()
                tracks = []
                for item in data.get("payload", {}).get("listens", []):
                    meta = item.get("track_metadata", {})
                    tracks.append({
                        "artist": meta.get("additional_info", {}).get("artist_names", "Unknown"),
                        "title": meta.get("track_name", "Unknown")
                    })
                return tracks
        except Exception as e:
            print(f"ListenBrainz error: {e}")
        return []

    # ==================== PUBLIC API ====================

    def from_listenbrainz(self, playlist_name: str, listenbrainz_user: str,
                          count: int = 20, description: str = "",
                          use_top: bool = True, dry_run: bool = False) -> dict:
        """Create playlist from ListenBrainz history."""
        if not self.is_authenticated():
            return {"error": "Not authenticated with Tidal. Run: python playlist_creator.py auth"}

        print(f"\n=== Creating '{playlist_name}' from ListenBrainz ===")
        print(f"User: {listenbrainz_user} | Count: {count} | Type: {'Top' if use_top else 'Recent'}\n")

        tracks = (self._fetch_listenbrainz_top(listenbrainz_user, count)
                  if use_top else self._fetch_listenbrainz_recent(listenbrainz_user, count))

        if not tracks:
            return {"error": "No tracks fetched from ListenBrainz"}

        playlist = self._get_or_create_playlist(
            playlist_name,
            description or f"Created from {listenbrainz_user}'s ListenBrainz history"
        )
        if not playlist:
            return {"error": "Failed to create playlist"}

        result = self._add_tracks(playlist, tracks, dry_run=dry_run)
        result["tracks_added"] = result.pop("added")
        result["playlist"] = playlist_name
        return result

    def from_tracks(self, playlist_name: str, tracks: list,
                    description: str = "", dry_run: bool = False) -> dict:
        """Create playlist from a list of tracks."""
        if not self.is_authenticated():
            return {"error": "Not authenticated with Tidal. Run: python playlist_creator.py auth"}

        print(f"\n=== Creating '{playlist_name}' from custom list ===")
        print(f"Tracks: {len(tracks)}\n")

        playlist = self._get_or_create_playlist(
            playlist_name,
            description or "Custom track list"
        )
        if not playlist:
            return {"error": "Failed to create playlist"}

        result = self._add_tracks(playlist, tracks, dry_run=dry_run)
        result["tracks_added"] = result.pop("added")
        result["playlist"] = playlist_name
        return result

    def export_playlist(self, playlist_name: str, output_file: str,
                        format: str = "tidal") -> dict:
        """Export a Tidal playlist to a file for third-party import."""
        playlist = self._get_playlist(playlist_name)
        if not playlist:
            return {"error": f"Playlist '{playlist_name}' not found"}

        try:
            tidal_tracks = playlist.tracks()
        except Exception as e:
            return {"error": f"Error fetching tracks: {e}"}

        lines = []
        for t in tidal_tracks:
            artist = t.artist.name if hasattr(t.artist, 'name') else str(t.artist)
            title = t.name
            if format == "tidal":
                lines.append(f"{artist} — {title}")
            elif format == "spotify":
                lines.append(f"{artist} {title}")
            elif format == "apple":
                lines.append(f"{artist} | {title}")

        Path(output_file).write_text("\n".join(lines))
        return {"exported": len(lines), "file": output_file, "format": format}


# ==================== CLI ====================

if __name__ == "__main__":
    if not TIDAL_AVAILABLE:
        print("Error: tidalapi and requests required. Run: pip install tidalapi requests")
        sys.exit(1)

    parser = argparse.ArgumentParser(description="Tidal Playlist Creator")
    sub = parser.add_subparsers(dest="command")

    # Auth
    sub.add_parser("auth", help="Authenticate with Tidal")

    # ListenBrainz
    lb = sub.add_parser("listenbrainz", help="Create playlist from ListenBrainz")
    lb.add_argument("name", help="Playlist name")
    lb.add_argument("--count", type=int, default=20, help="Number of tracks (default: 20)")
    lb.add_argument("--top", action="store_true", default=True, help="Use top tracks (default)")
    lb.add_argument("--recent", dest="top", action="store_false", help="Use recent listens")
    lb.add_argument("--user", default=None, help="ListenBrainz username")
    lb.add_argument("--dry-run", action="store_true", help="Show without adding")

    # Custom
    custom = sub.add_parser("custom", help="Create playlist from custom track list")
    custom.add_argument("name", help="Playlist name")
    custom.add_argument("--tracks", default="[]", help="JSON array of {artist, title} objects")
    custom.add_argument("--dry-run", action="store_true", help="Show without adding")

    # Export
    export = sub.add_parser("export", help="Export playlist to file")
    export.add_argument("name", help="Playlist name")
    export.add_argument("--format", default="tidal", choices=["tidal", "spotify", "apple"])
    export.add_argument("--output", default="playlist_export.txt", help="Output file")

    args = parser.parse_args()

    creator = PlaylistCreator()

    if args.command == "auth":
        if creator.is_authenticated():
            session = creator._get_session()
            print(f"✓ Already authenticated as {session.user.first_name}")
        else:
            url = creator.start_auth()
            print(f"Visit this URL:\n{url}\n")
            print("Waiting for authorization...")
            if creator.complete_auth():
                session = creator._get_session()
                print(f"✓ Authenticated as {session.user.first_name}")
            else:
                print("✗ Authentication failed")

    elif args.command == "listenbrainz":
        if not creator.is_authenticated():
            print("Not authenticated. Run: python playlist_creator.py auth")
            sys.exit(1)

        if not args.user:
            print("Error: --user required (your ListenBrainz username)")
            sys.exit(1)

        result = creator.from_listenbrainz(
            args.name,
            listenbrainz_user=args.user,
            count=args.count,
            use_top=args.top,
            dry_run=args.dry_run
        )
        if "error" in result:
            print(f"Error: {result['error']}")
        else:
            print(f"\n✓ Done — {result['tracks_added']} added, {result['skipped']} skipped, {result['failed']} failed")

    elif args.command == "custom":
        if not creator.is_authenticated():
            print("Not authenticated. Run: python playlist_creator.py auth")
            sys.exit(1)

        try:
            tracks = json.loads(args.tracks)
        except json.JSONDecodeError:
            print("Error: --tracks must be valid JSON")
            sys.exit(1)

        result = creator.from_tracks(args.name, tracks, dry_run=args.dry_run)
        if "error" in result:
            print(f"Error: {result['error']}")
        else:
            print(f"\n✓ Done — {result['tracks_added']} added, {result['skipped']} skipped, {result['failed']} failed")

    elif args.command == "export":
        result = creator.export_playlist(args.name, args.output, format=args.format)
        if "error" in result:
            print(f"Error: {result['error']}")
        else:
            print(f"✓ Exported {result['exported']} tracks to {result['file']} ({result['format']} format)")

    else:
        parser.print_help()
