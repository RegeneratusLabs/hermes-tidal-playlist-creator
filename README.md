# Hermes Tidal Playlist Creator

Create Tidal playlists from ListenBrainz history or custom track lists.

## Features

- Import from ListenBrainz (top tracks or recent listens)
- Custom track lists via JSON
- Export to TuneMyMusic / Soundiiz format
- Rate-limit safe (3s delays)
- Dry-run mode

## Install

```bash
hermes skills install https://github.com/RegeneratusLabs/hermes-tidal-playlist-creator
pip install tidalapi requests
```

## Quick Start

```bash
# Authenticate
python playlist_creator.py auth

# From ListenBrainz
python playlist_creator.py listenbrainz "My Top 20" --user your_username --count 20

# From custom tracks
python playlist_creator.py custom "Road Trip" --tracks '[{"artist": "Mac Miller", "title": "Hurt Feelings"}]'

# Export for other services
python playlist_creator.py export "My Playlist" --format spotify --output tracks.txt
```

## Requirements

- Python 3.8+
- `tidalapi`
- `requests`

## License

MIT
