# How nginx.conf passes a request on to the backend (included in each proxied location).
proxy_http_version 1.1;
proxy_set_header Connection "";
proxy_set_header Host $host;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;   # the browser's address, for login throttling and logs
proxy_set_header X-Forwarded-Proto $fwd_proto;
proxy_read_timeout 300s;          # an upload or a slow answer
proxy_send_timeout 300s;
proxy_request_buffering off;      # big uploads go straight through
