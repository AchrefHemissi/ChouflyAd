# How nginx.conf passes a request on to the backend (included in each proxied location).
proxy_http_version 1.1;
proxy_set_header Connection "";
proxy_set_header Host $host;
# The visitor's real address only (see "the visitor's real address" in nginx.conf), replacing whatever the visitor
# sent: never $proxy_add_x_forwarded_for, which keeps the visitor's own header and lets them choose their address.
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $fwd_proto;
proxy_read_timeout 300s;          # an upload or a slow answer
proxy_send_timeout 300s;
proxy_request_buffering off;      # big uploads go straight through
