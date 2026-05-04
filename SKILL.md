---
name: tidal-playlist-creator
description: Create Tidal playlists from ListenBrainz listening history or custom track lists. Supports bulk creation, rate-limit safe operations, and export to third-party services.
tags: [music, tidal, listenbrainz, playlist, bulk, automation]
---

# Tidal Playlist Creator

Build Tidal playlists from your ListenBrainz history or custom track lists. Rate-limit safe, bulk-ready.

## What It Does

- **ListenBrainz History** — Import your most-listened tracks as a playlist
- **Custom Track Lists** — Pass a list of artist/title dicts
- **Rate Limit Safe** — 3 second delays to avoid Tidal API 412 errors
- **Export Mode** — Generate track lists for TuneMyMusic/Soundiiz import
- **No Duplicates** — Checks existing playlists before adding

## Installation

```bash
hermes skills install https://github.com/RegeneratusLabs/hermes-tidal-playlist-creator
```

## Setup

```bash
pip install tidalapi requests
```

Authenticate with Tidal:
```bash
python playlist_creator.py auth
```

## Usage

### Create from ListenBrainz History

```bash
# Top 20 tracks from your ListenBrainz profile
python playlist_creator.py listenbrainz "My Top Tracks" --count 20

# Top 50 most played
python playlist_creator.py listenbrainz "2024 Favourites" --count 50
```

### Create from Custom Track List

```bash
python playlist_creator.py custom "Chill Sunday" --tracks '
[
  {"artist": "East Forest", "title": "Home"},
  {"artist": "Mac Miller", "title": "Hurt Feelings"},
  {"artist": "Lord Huron", "title": "The Night We Met"}
]
'
```

### Export for TuneMyMusic / Soundiiz

```bash
# Generate a track list file to import into other services
python playlist_creator.py export "My Tidal Export" --format tidal --output tracks.txt
```

### Options

```
--count N       Number of tracks to import from ListenBrainz (default: 20)
--format        Export format: tidal, spotify, apple (default: tidal)
--output        Output file path (for export mode)
--dry-run       Show what would be added without adding
```

## Programmatic Usage

```python
from playlist_creator import PlaylistCreator

creator = PlaylistCreator()

# From ListenBrainz
creator.from_listenbrainz(
    "My Morning Mix",
    listenbrainz_user="your_username",
    count=30
)

# From custom list
creator.from_tracks(
    "Road Trip",
    tracks=[
        {"artist": "Kendrick Lamar", "title": "Swimming Pools"},
        {"artist": "Mac Miller", "title": "Applause"},
        {"artist": "Kid Cudi", "title": "Pursuit of Happiness"},
    ]
)
```

## Cron Integration

Build playlists on a schedule:

```bash
# Weekly "Discover" playlist every Monday
hermes cron create "0 9 * * 1" --prompt "cd ~/.hermes/skills/tidal-playlist-creator && python playlist_creator.py listenbrainz 'Weekly Discover' --count 25"
```
