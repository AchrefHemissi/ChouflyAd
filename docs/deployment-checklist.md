# Deployment checklist: protecting the server

What to set up on the server itself. The app's own protections (rate limits, the real visitor address) are in the
code: see `backend/app/services/limits.py` and [security/2026-12-11-rate-limits](security/2026-12-11-rate-limits/REPORT.md).

The order matters: each step closes a door the next one relies on.

## 1. SSH: keys only

Password guessing on SSH is the most common attack on any server. Whoever gets in owns everything.

- [ ] Log in with an SSH key (`ssh-copy-id you@server`), and check that it works.
- [ ] In `/etc/ssh/sshd_config`: `PasswordAuthentication no` and `PermitRootLogin no`, then `sudo systemctl restart ssh`.

## 2. Firewall: only the doors you use

- [ ] `sudo ufw default deny incoming`, `sudo ufw allow 22,80,443/tcp`, `sudo ufw enable`.
- [ ] `sudo ufw limit 22/tcp`: slows down repeated SSH connections from one address.
- [ ] **Docker goes around ufw** for the ports it publishes. Keep every port in `docker-compose.yml` on `127.0.0.1`
      (as `"127.0.0.1:8000:8080"` is); never write `"8000:8080"`. The database publishes none.

## 3. Caddy: HTTPS in front

- [ ] Caddy **2.5 or later** (`caddy version`), with **no `trusted_proxies`** setting: it then writes the visitor's
      real address in `X-Forwarded-For`, and nginx believes it from Caddy only.
- [ ] `/etc/caddy/Caddyfile`:

  ```
  {
      servers {
          timeouts {
              read_header 10s
              idle 2m
          }
      }
  }

  chouflyad.com {
      header Strict-Transport-Security "max-age=31536000; includeSubDomains"
      reverse_proxy 127.0.0.1:8000
  }
  ```

  The timeouts cut off visitors who send their request very slowly (they would hold connections open).
  `Strict-Transport-Security` tells browsers to always use HTTPS for the site.

## 4. Emails: "forgot password" needs them

- [ ] An account with an email service that speaks SMTP (Brevo, Resend, Amazon SES, Postmark…).
- [ ] Add `chouflyad.com` to it, and put the records it gives you in the domain's DNS: **SPF** and **DKIM** (they
      prove the service may send for the domain), and a **DMARC** record. Without them, the emails land in spam.
- [ ] In `.env`: `SMTP_HOST`, `SMTP_PORT` (587), `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM=chouflyAd <no-reply@chouflyad.com>`
      and `APP_URL=https://chouflyad.com` (the links in the emails use it).
- [ ] Try it: "Forgot password?" on the log-in page with your own address; the email must arrive in the inbox, not spam.
- [ ] Optional: to **receive** email at an address like `support@chouflyad.com` (no mailbox to buy), forward it to
      your own inbox for free: [email-forwarding.md](email-forwarding.md).

## 5. fail2ban: turn refusals into firewall bans

When an address piles up refusals, fail2ban bans it in the firewall for a while: its next requests never reach
Caddy, nginx or Python.

- [ ] `sudo apt install fail2ban`. The `sshd` jail is on by default.
- [ ] A jail for the app: addresses with many `429` (rate limited) or `401` on `/api/auth/login` in the logs of the
      `frontend` container (nginx), banned for an hour. Test it on a staging copy before production.

## 6. Updates and disk space

- [ ] `sudo apt install unattended-upgrades` and `sudo dpkg-reconfigure unattended-upgrades`: security updates install
      themselves.
- [ ] Update the images now and then: `make deploy` rebuilds them on the latest base images.
- [ ] An alert when the disk is getting full (for example at 80%): uploads, videos and the database share it, and
      the whole app stops when it is full.

## 7. Your hosting provider

- [ ] Check whether it includes protection against large floods (many do, for free: Hetzner, OVH…), and turn it on.
      Nothing on the server itself can stop a flood large enough to fill its connection.

## Later: Cloudflare and Turnstile

When the app needs protection against attacks from many addresses at once: Cloudflare in front (floods, robots, the
server's address hidden), and Turnstile on sign-up and log-in. See risk 2 in
[security/2026-12-11-rate-limits](security/2026-12-11-rate-limits/REPORT.md). Caddy then has to trust only
Cloudflare's address ranges and read `CF-Connecting-IP`.
