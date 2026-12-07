# Docker and docker compose

## Image and container
- An **image** is a packaged copy of a program with everything it needs (Python, ffmpeg, fonts, our code). It's
  built from a `Dockerfile`, a recipe of steps.
- A **container** is a running copy of an image, isolated from the rest of the server.

Our images:
- `backend/Dockerfile`: Python 3.12, ffmpeg, Arabic fonts, the API.
- `frontend/Dockerfile`: built in two **stages**.
  1. A Node image runs `npm ci` and `npm run build`.
  2. Only the built files are copied into a small nginx image.

  Node and `node_modules` never reach the server.

## docker compose
`docker-compose.yml` describes several containers that work together (**services**) and starts them with one
command.

| Service | What | Reachable from |
|---|---|---|
| `db` | PostgreSQL | only the other containers |
| `backend` | the API | only the other containers |
| `frontend` | nginx | `127.0.0.1:8000` on the server (Caddy points there) |

Inside compose, containers find each other **by service name**: nginx calls `http://backend:8000`. Docker keeps a
small internal address book (DNS) for that.

## Volumes: data that survives
A container's own files are thrown away when it is rebuilt. **Volumes** are folders that survive:
- `pgdata`: the database;
- `media`: photos, voices, videos;
- `appdata`: the backend's data folder.

Renaming a service (we renamed `app` to `backend`) does not touch the volumes.

## Healthchecks and `depends_on`
A **healthcheck** is a small test Docker runs every 30 seconds ("does `/healthz` answer?"). `depends_on` with
`condition: service_healthy` means:
- the backend starts only once the database is healthy;
- the frontend starts only once the backend is healthy.

## Orphans
An **orphan** is a container from a service that no longer exists in the compose file. After renaming `app` to
`backend`, the old `app` container would keep running and holding port 8000. `--remove-orphans` stops it:

```
docker compose up -d --build --remove-orphans
```

## Commands we use
| Command | Does |
|---|---|
| `docker compose up -d --build` | build what changed and start everything in the background |
| `docker compose ps` | list the containers and their health |
| `docker compose logs -f backend` | follow the backend's log |
| `docker compose exec backend python -m app.cli …` | run a command inside the backend container |
| `docker compose down` | stop and remove the containers (add `-v` to also delete the volumes, which erases the data) |
