# Nextiquity marketing site

Static apex site for **nextiquity.com** (and www):

- Public landing with clear **US** / **India** market branch
- `/admin.html` platform entry: pick region → sign in to that StockNova stack

Regional product apps stay on subdomains only:

| Host | App |
|------|-----|
| `https://nextiquity.com` | This marketing site |
| `https://us.nextiquity.com` | StockNova US |
| `https://in.nextiquity.com` | StockNova India |

## Deploy on the VPS

```bash
cd /root/stocknova
git pull origin main
chmod +x deploy/enable_marketing.sh
bash deploy/enable_marketing.sh enable nextiquity.com gopi.k@live.com
```

If another nginx site currently owns `nextiquity.com` (e.g. a default app), remove its `server_name` claim first.

### CORS for Platform admin login

Cross-origin login from the apex to regional APIs needs both regional backends to allow the marketing origins, e.g.:

```text
CORS_ORIGINS=https://us.nextiquity.com,https://nextiquity.com,https://www.nextiquity.com
```

and for India:

```text
CORS_ORIGINS=https://in.nextiquity.com,https://nextiquity.com,https://www.nextiquity.com
```

Then restart the corresponding backend containers. Deep links to regional `/login` always work without CORS.
