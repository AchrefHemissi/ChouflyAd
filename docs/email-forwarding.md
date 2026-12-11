# Receiving email at @chouflyad.com for free (forwarding)

How to get emails sent to an address like `support@chouflyad.com` into your own inbox (Gmail, Outlook…), without
paying for a mailbox. You only need the domain.

## Sending and receiving are separate

| | What it needs | Cost |
|---|---|---|
| **Sending** from `no-reply@chouflyad.com` (the app's emails) | an email service and its SPF and DKIM records in the domain's DNS: [deployment checklist](deployment-checklist.md), step 4 | free (Brevo, Resend…) |
| **Receiving** at `support@chouflyad.com` | **MX** records pointing to a service that receives the emails and **forwards** them to your inbox | free (this page) |

`no-reply@` doesn't need any of this: nobody reads it. Forwarding is for addresses people should be able to write
to: `support@`, `contact@`, `hello@`.

## How forwarding works

```
someone writes to support@chouflyad.com
        ↓  the domain's MX records say where its email goes
a forwarding service (Cloudflare, ImprovMX…)
        ↓  forwards it, keeping nothing
your-name@gmail.com
```

No inbox at `@chouflyad.com`: the emails just pass through.

## Choose one service

| Service | Good for | Catch |
|---|---|---|
| **Cloudflare Email Routing** | the simplest; it adds the DNS records for you | the domain's DNS must be managed by Cloudflare (the domain stays where you bought it, only its nameservers change). The [later Cloudflare protection](deployment-checklist.md) needs that move anyway. |
| **ImprovMX** | keeping the DNS where it is today | you add the records by hand; the free plan is for one domain (check its current limits) |

Use **only one**: a domain's email goes to one place, so two forwarding services would fight over the MX records.

## Option A: Cloudflare Email Routing

1. Create a free account at cloudflare.com, **Add a site**, `chouflyad.com`, the **Free** plan.
2. Cloudflare gives you two nameservers. At the company where you bought the domain, replace its nameservers with
   these two. It takes from a few minutes to a few hours.
   - Cloudflare first copies your current DNS records: check that they are all there before switching.
3. In the Cloudflare dashboard: `chouflyad.com` → **Email** → **Email Routing** → **Get started**.
4. **Destination address:** your own email (`your-name@gmail.com`). Cloudflare sends it a confirmation email: click
   the link in it.
5. **Custom address:** `support` → send to `your-name@gmail.com`. Add as many as you want (`contact`, `hello`…).
   - Optional: the **catch-all** sends every other address at `@chouflyad.com` to you too. Handy, but it also
     catches spam sent to made-up addresses.
6. Cloudflare offers to add the DNS records (**MX** and **SPF**): accept.

## Option B: ImprovMX

1. Create a free account at improvmx.com and add `chouflyad.com`, with your own email as the destination.
2. At the company where you bought the domain, in its DNS settings, add the records ImprovMX shows. They look like:

   | Type | Name | Value | Priority |
   |---|---|---|---|
   | MX | `@` | `mx1.improvmx.com` | 10 |
   | MX | `@` | `mx2.improvmx.com` | 20 |
   | TXT | `@` | `v=spf1 include:spf.improvmx.com ~all` | |

   Use the exact values ImprovMX shows, in case they change. Remove any other **MX** record already there.
3. Back in ImprovMX, wait until the domain shows as set up, then add the aliases: `support` → your email.

## One SPF record only

A domain may have **only one** SPF record (the `TXT` that starts with `v=spf1`). Once you both **send** (Brevo,
Resend…) and **receive** (Cloudflare, ImprovMX), each service asks for its own: don't add two, merge them into one
line. For example, Brevo plus Cloudflare:

```
v=spf1 include:spf.brevo.com include:_spf.mx.cloudflare.net ~all
```

Take the `include:` parts from what each of your services shows. With two SPF records, receivers ignore both, and
your emails land in spam.

## Check that it works

- [ ] From another address (not the one you forward to), write to `support@chouflyad.com`.
- [ ] It arrives in your inbox within a minute. If it doesn't, look in spam.
- [ ] Still nothing: check the MX records with a DNS lookup site (search for "MX lookup chouflyad.com").

## Optional: reply as support@chouflyad.com

Replies from Gmail come from your Gmail address. To have them come from `support@chouflyad.com`, Gmail can send
through the email service you already use for the app:

1. Gmail → **Settings** → **Accounts and Import** → **Send mail as** → **Add another email address**.
2. Name `chouflyAd`, address `support@chouflyad.com`.
3. SMTP server: the one from your email service (the same `SMTP_HOST`, port 587, user and password as in the
   server's `.env`).
4. Gmail sends a code to `support@chouflyad.com`: forwarding brings it to your inbox. Type it in.

When you reply, choose `support@chouflyad.com` in the **From** field.
