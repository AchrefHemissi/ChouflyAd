# The security headers the backend puts on its own answers (app/main.py), for what nginx answers itself.
# (nginx forgets the add_header lines above a location that has its own, so each such location includes this.)
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "DENY" always;
add_header Referrer-Policy "same-origin" always;
