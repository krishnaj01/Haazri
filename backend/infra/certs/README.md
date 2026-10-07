# TLS certificates (not committed)

WebAuthn and the camera API only work over HTTPS, including on phones on your LAN.

```bash
# one-time: trust a local CA on this machine (and install rootCA.pem on test phones)
mkcert -install
# issue a cert for the host name phones will use, plus localhost
mkcert -cert-file cert.pem -key-file key.pem attendance.local localhost 127.0.0.1 <your-LAN-IP>
```

Point `attendance.local` at this machine (router DNS or `/etc/hosts`), set `PUBLIC_HOST`
/ `PUBLIC_URL` in `backend/.env`, and register `https://attendance.local/api/v1/auth/google/callback`
as an authorised redirect URI in the Google Cloud console.
