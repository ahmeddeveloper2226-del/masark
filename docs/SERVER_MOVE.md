# Moving Masark off the laptop

Today Masark is online only while this laptop and Weghtk's containers are running. These steps move it to a small
cloud server. The address stays `masark.weghtk.dpdns.org`, so the installed apps and the QR code keep working.

Student data stays in Firestore. Only the community's photos and PDFs live on the laptop and have to be copied.

## 1. The server
Any Linux server with Docker: Ubuntu 24.04, 2 GB of RAM, 20 GB of disk. Choose a region near Egypt (Europe or the
Middle East). On the server:

```
curl -fsSL https://get.docker.com | sh
git clone https://github.com/ahmeddeveloper2226-del/masark.git && cd masark
```

## 2. The files that are not in GitHub
Copy these from the laptop to the same place on the server (with `scp`, never by e-mail or chat):

| File | What it is |
|---|---|
| `backend/.env` | keys and settings |
| `backend/secrets/` | the Firebase service account |
| `downloads/masark.apk` | the app behind the QR code |

Then, on the server: `chmod 600 backend/.env && chmod -R a+rX backend/secrets` (the container must be able to read them).

## 3. The community's files
On the laptop (PowerShell):

```
docker run --rm -v masark_uploads:/data:ro -v ${PWD}:/out alpine tar czf /out/uploads.tgz -C /data .
```

Copy `uploads.tgz` to the server, then on the server:

```
docker run --rm -v masark_uploads:/data -v $PWD:/in alpine sh -c "tar xzf /in/uploads.tgz -C /data && chown -R 1000:1000 /data"
```

## 4. The tunnel
In Cloudflare > Networking > Tunnels there is an unused tunnel named **`masark`**. Copy **its** token into a file
called `cloud.env` next to `docker-compose.yml`, as `TUNNEL_TOKEN=...`.

Never use the `weghtk` tunnel's token here: two connectors on one tunnel break both apps.

## 5. Start, then switch
```
docker compose -f docker-compose.yml -f docker-compose.cloud.yml up -d --build
curl http://localhost:8001/health
```

When that answers `{"status":"ok"}`, switch the address in Cloudflare:
1. Tunnel `weghtk` > Routes: delete `masark.weghtk.dpdns.org`.
2. Tunnel `masark` > Routes: add `masark.weghtk.dpdns.org` → `http://api:8000`.

Open `https://masark.weghtk.dpdns.org/health` and `/teacher`, `/school` and `/owner`, and sign in on a phone.

Then stop Masark on the laptop with `docker compose down`. **Do not add `-v`**, which would delete the uploads. The
laptop's copy is your way back: start it again and move the route back.

## After the move
- **Update:** `git pull`, then the `up -d --build` command again.
- **Backups:** turn on Firestore's scheduled backups in the Google Cloud console, and run step 3's first command
  weekly for the uploads.
- **Not done here:** rate limits are kept in memory. That is right for one server; several servers would need Redis.
