# Kortex Docker Startup Fixes

This document outlines the root causes and solutions for the issues preventing the Kortex API and UI from running correctly in Docker.

## 1. Backend API Crash Loop (`kortex-core`)

> [!WARNING]
> **Symptom:** The `kortex-core` container was repeatedly crashing and restarting instantly, preventing the API from becoming available.

**Root Cause:**
Inside the database schema definition (`kortex/kortex-core/kortex/storage/models.py`), the `IndexedFile` model used the column name `metadata`. In the SQLAlchemy ORM library, `metadata` is a strictly reserved internal attribute. Using it as a column name caused an immediate `InvalidRequestError` when the server tried to boot up.

**The Fix:**
Renamed the offending column from `metadata` to `file_metadata` in the `IndexedFile` model.

```diff
  class IndexedFile(Base):
      # ...
-     metadata: Mapped[Optional[str]] = mapped_column(
+     file_metadata: Mapped[Optional[str]] = mapped_column(
          Text, nullable=True,
          comment="JSON: extra metadata like image dimensions, audio duration, etc."
      )
```

## 2. Frontend UI Connection Issue (`kortex-ui`)

> [!WARNING]
> **Symptom:** The `kortex-ui` container was running, but loading `http://localhost:3420` resulted in an `Empty reply from server` error.

**Root Cause:**
There was a mismatch between the Docker port forwarding and the internal web server (NGINX) configuration. 
- In your `docker-compose.yml`, the UI service mapped the host port `3420` to the container port `80` (`3420:80`). This means Docker expects NGINX to be listening on port `80`.
- However, your `nginx.conf` (`kortex/kortex-ui/nginx.conf`) was hardcoded to listen on port `3420`. Because nothing was listening on port `80` inside the container, Docker dropped the connection.

**The Fix:**
Updated `nginx.conf` to correctly listen on port `80`.

```diff
  server {
-     listen 3420;
+     listen 80;
      server_name localhost;
      root /usr/share/nginx/html;
```

---

> [!TIP]
> **Final Resolution:** After applying these two code fixes, I ran `docker compose up -d --build` to recompile the images and restart the stack. Both the UI and API are now healthy and reachable on their respective ports.
