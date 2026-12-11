#!/usr/bin/env bash
set -Eeuo pipefail
stage='configuration'
trap 'echo "Installation interrompue : $stage (ligne $LINENO)." >&2' ERR
[[ "${CF_ACCOUNT_ID:-}" =~ ^[a-f0-9]{32}$ && -n "${CF_TOKEN:-}" ]] || { echo 'Configurer les deux secrets Cloudflare.'; exit 1; }
root="https://api.cloudflare.com/client/v4/accounts/$CF_ACCOUNT_ID"
api() { curl --fail --silent --show-error --max-time 60 -H "Authorization: Bearer $CF_TOKEN" "$@" | jq 'if .success == true then .result else error("API Cloudflare : refus") end'; }
stage='sous-domaine Workers'; echo "$stage"
sub=$(api "$root/workers/subdomain" | jq -er '.subdomain')
[[ "$sub" =~ ^celebreagent(-[a-z0-9]+)*$ ]] || { echo 'Sous-domaine workers.dev pseudonyme requis (celebreagent).'; exit 1; }
stage='recherche D1'; echo "$stage"
dbs=$(api "$root/d1/database?name=lgh-likes&per_page=100")
count=$(jq '[.[] | select(.name=="lgh-likes")] | length' <<<"$dbs")
[[ "$count" -le 1 ]] || { echo 'Plusieurs bases homonymes.'; exit 1; }
stage='création ou reprise D1'; echo "$stage"
if [[ "$count" == 0 ]]; then
  db=$(api -X POST -H 'Content-Type: application/json' -d '{"name":"lgh-likes","jurisdiction":"eu"}' "$root/d1/database")
else
  db=$(jq -e '.[] | select(.name=="lgh-likes")' <<<"$dbs")
fi
id=$(jq -er '.uuid' <<<"$db")
[[ "$id" =~ ^[a-f0-9-]{36}$ ]]
stage='juridiction D1'; echo "$stage"
api "$root/d1/database/$id" | jq -e '.jurisdiction=="eu"' >/dev/null
stage='schéma D1'; echo "$stage"
jq -n --rawfile sql likes/schema.sql '{sql:$sql}' > "$RUNNER_TEMP/lgh-schema.json"
api -X POST -H 'Content-Type: application/json' --data-binary @"$RUNNER_TEMP/lgh-schema.json" "$root/d1/database/$id/query" | jq -e 'all(.[]; .success==true)' >/dev/null
stage='transfert Worker'; echo "$stage"
jq -n --arg id "$id" '{main_module:"worker.mjs",compatibility_date:"2025-11-05",bindings:[{type:"d1",name:"DB",id:$id}],observability:{enabled:false},logpush:false}' > "$RUNNER_TEMP/lgh-metadata.json"
api -X PUT -F "metadata=@$RUNNER_TEMP/lgh-metadata.json;type=application/json" -F "worker.mjs=@likes/worker.mjs;type=application/javascript+module" "$root/workers/scripts/lgh-likes" >/dev/null
stage='journalisation Worker'; echo "$stage"
api -X PATCH -H 'Content-Type: application/json' -d '{"observability":{"enabled":false,"logs":{"enabled":false,"invocation_logs":false},"traces":{"enabled":false}},"logpush":false}' "$root/workers/scripts/lgh-likes/script-settings" >/dev/null
settings=$(api "$root/workers/scripts/lgh-likes/script-settings")
jq '{observability_defined:has("observability"),observability_null:(.observability==null),enabled:.observability.enabled,logs:.observability.logs.enabled,traces:.observability.traces.enabled,logpush,tail_count:((.tail_consumers // [])|length)}' <<<"$settings"
jq -e 'has("observability") and (.observability==null or (.observability.enabled==false and .observability.logs.enabled!=true and .observability.traces.enabled!=true)) and .logpush!=true and ((.tail_consumers // [])|length)==0' <<<"$settings" >/dev/null
stage='activation Worker'; echo "$stage"
api -X POST -H 'Content-Type: application/json' -d '{"enabled":true,"previews_enabled":false}' "$root/workers/scripts/lgh-likes/subdomain" >/dev/null
api "$root/workers/scripts/lgh-likes/subdomain" | jq -e '.enabled==true and .previews_enabled==false' >/dev/null
stage='lecture publique'; echo "$stage"
endpoint="https://lgh-likes.$sub.workers.dev"
for attempt in {1..12}; do
  if curl --fail --silent --show-error --max-time 15 "$endpoint/likes/2026-12-11" | jq -e '.day=="2026-12-11" and (.total|type=="number")' >/dev/null; then
    echo "Compteur Cloudflare vérifié : $endpoint"
    stage='essai réel du POST'
    # Un seul vote technique, retiré atomiquement après confirmation.
    result=$(curl --silent --show-error --max-time 25 -X POST -H 'Origin: https://celebreagent.github.io' -H 'Content-Length: 0' "$endpoint/likes/2026-12-11")
    if ! jq -e '.day=="2026-12-11" and (.total|type=="number") and .total>=1' <<<"$result" >/dev/null; then
      jq -c '{error}' <<<"$result" || true
      echo 'POST distant non confirmé.'; exit 1
    fi
    stage='retrait du vote technique'
    api -X POST -H 'Content-Type: application/json' --data '{"sql":"UPDATE likes SET total=total-1 WHERE day=? AND total>0","params":["2026-12-11"]}' "$root/d1/database/$id/query" | jq -e 'all(.[]; .success==true and .meta.changes==1)' >/dev/null
    echo 'POST distant réussi ; vote technique retiré.'
    exit 0
  fi
  sleep 5
done
echo 'Service créé, lecture publique non confirmée.'
exit 1
