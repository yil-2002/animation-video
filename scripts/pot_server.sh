#!/usr/bin/env bash
# bgutil PO Token HTTP server for yt-dlp (127.0.0.1:4416). The bgutil-ytdlp-pot-provider pip plugin asks it for
# a PO token, so YouTube works without cookies. Runs in the background; never fails the job (yt-dlp then
# still tries without a token).
set -u
docker run -d --name bgutil-pot --restart unless-stopped -p 127.0.0.1:4416:4416 \
  brainicism/bgutil-ytdlp-pot-provider >/dev/null 2>&1 || { echo "::warning::bgutil PO token server did not start"; exit 0; }
for i in $(seq 1 30); do
  if curl -s -o /dev/null http://127.0.0.1:4416/ping; then echo "bgutil PO token server: ready (127.0.0.1:4416)"; exit 0; fi
  sleep 2
done
echo "::warning::bgutil PO token server is not answering on 127.0.0.1:4416"
docker logs bgutil-pot 2>&1 | tail -5
exit 0
