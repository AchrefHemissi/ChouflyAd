# Object storage (R2) and CDN

## Today
Every photo, recording, image, clip and final video is a file on the server's disk (the `media` Docker volume). The
backend sends them at `/files/<ad>/...`, only to the ad's owner.

**The limits:**
- the disk fills up (videos are big);
- a second server can't see the first one's files;
- every video download goes through our backend;
- backing up means copying the whole volume.

## Object storage
**Object storage** is a storage service in the cloud: you put files ("objects") in a **bucket** over the internet,
and get them back by name. There's no disk to manage and practically no size limit.
- **Amazon S3** is the best-known one.
- **Cloudflare R2** works the same way (same API) and charges **no download fees** ("egress"), which matters for
  video.

## CDN
A **CDN** (content delivery network) keeps copies of files on servers all around the world, so a visitor downloads
from a nearby one: faster for them, and no load on our server. Cloudflare puts R2 behind its CDN.

## Keeping files private: signed links
Our media is private (an ad belongs to its owner). Instead of serving files itself, the backend gives the browser
a **signed link**: a URL with a signature and an expiry (for example, valid 1 hour). Only someone our backend gave
the link to can download the file, and only until it expires.

## When we add it
When the disk gets full, or for a second server (decision [006](../decisions/006-scaling-order.md)). Processes on the
same machine can share the disk, so R2 is not needed for stage 2.
