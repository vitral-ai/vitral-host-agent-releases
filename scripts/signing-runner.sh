#!/usr/bin/env bash
# On-demand, single-use runners for host-agent releases (vitral-lane-sign) and
# for staging deploy / verification runs (vitral-lane-deploy).
#
# Creates a brand-new Azure VM from the stock Ubuntu 24.04 image, registers
# just-in-time (single-job, ephemeral) runners on it in the restricted
# `vitral-lane-sign` runner group, lets the release jobs run, then deletes the
# VM, its disk and its resource group, and removes any leftover runners.
#
# Nothing keeps running afterwards: no service, timer or autoscaler. The script
# exits by itself when the release jobs are done (idle limit) or at the hard
# time cap, whichever comes first, and always cleans up on exit.
#
# Usage (release owner, from any machine with gh (admin:org) and az logged in):
#   scripts/signing-runner.sh --tag host-agent-v0.4.41 --tag host-agent-publish-v0.4.41
# Staging deploy / verification (workflows already allow-listed in the group):
#   scripts/signing-runner.sh --group vitral-lane-deploy
# Release Tooling Contracts 'contracts' job of one vitralai PR (PR code + review app key):
#   scripts/signing-runner.sh --group vitral-lane-rtc --pr 1481
#
# Options:
#   --group G              Runner group and label: vitral-lane-sign (default),
#                          vitral-lane-deploy or vitral-lane-rtc.
#   --repo R               (vitral-lane-rtc) repo of the following --pr (default vitralai;
#                          also vitral_landing). Give it before --pr.
#   --pr N                 (vitral-lane-rtc) allow release_tooling_contracts.yml at
#                          vitralai PR N's head branch and head commit (same-repo PRs
#                          only), while this runs. Repeatable.
#   --tag TAG              Release tag whose workflow may use the group while this
#                          runs (host-agent-v* -> vitralai host-agent-release.yml,
#                          host-agent-publish-v* -> sign-host-release.yml). Repeatable.
#                          Tags that do not exist yet are added as soon as they appear.
#   --allow-workflow REF   Extra owner/repo/.github/workflows/file.yml@ref to allow
#                          while this runs (dry runs only). Repeatable.
#   --parallel N           Start N independent single-use VMs at once (batches).
#   --cap-minutes N        Hard time cap (default 150).
#   --idle-minutes N       Stop after N minutes with no job (default 20).
#   --location L           Azure region (default centralus).
#   --size S               VM size (default Standard_E4s_v3).
#
# Tokens (JIT runner configs) only touch 0600 files in a private temp dir that
# is deleted on exit; they are never printed.
set -euo pipefail

ORG=vitral-ai
GROUP_NAME=vitral-lane-sign
LABEL=vitral-lane-sign
CAP_MIN=150
IDLE_MIN=20
LOCATION=centralus
SIZE=Standard_E4s_v3
RUNNER_VERSION=2.339.1
TAGS=()
PARALLEL=1
ORIG_ARGS=("$@")
EXTRA=()

while [ $# -gt 0 ]; do
  case "$1" in
    --group) GROUP_NAME="$2"; LABEL="$2"; shift 2 ;;
    --parallel) PARALLEL="$2"; shift 2 ;;
    --tag) TAGS+=("$2"); shift 2 ;;
    --repo) PR_REPO="$2"; shift 2 ;;
    --pr) # GitHub rejects refs/pull/* in allow-lists; use the PR's own head branch and head commit
          _pr=$(gh api "repos/$ORG/${PR_REPO:-vitralai}/pulls/$2" -q '"\(.head.repo.full_name) \(.head.ref) \(.head.sha)"')
          set -- "$@"; read -r _repo _ref _sha <<<"$_pr"
          [ "$_repo" = "$ORG/${PR_REPO:-vitralai}" ] || { echo "PR $2 is from a fork; refusing" >&2; exit 2; }
          EXTRA+=("pr:${PR_REPO:-vitralai}#$2"); shift 2 ;;
    --allow-workflow) EXTRA+=("$2"); shift 2 ;;
    --cap-minutes) CAP_MIN="$2"; shift 2 ;;
    --idle-minutes) IDLE_MIN="$2"; shift 2 ;;
    --location) LOCATION="$2"; shift 2 ;;
    --size) SIZE="$2"; shift 2 ;;
    -h|--help) sed -n '2,36p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
case "$GROUP_NAME" in vitral-lane-sign|vitral-lane-deploy|vitral-lane-rtc) ;; *) echo "unsupported group $GROUP_NAME" >&2; exit 2 ;; esac
[ "$GROUP_NAME" != vitral-lane-sign ] || [ ${#TAGS[@]} -gt 0 ] || [ ${#EXTRA[@]} -gt 0 ] || { echo "give at least one --tag" >&2; exit 2; }

if [ "${PARALLEL:-1}" -gt 1 ]; then  # fan out: N independent single-use VMs, each serving queued jobs
  rest=(); skip=0; for a in "${ORIG_ARGS[@]}"; do if [ $skip = 1 ]; then skip=0; continue; fi; [ "$a" = --parallel ] && { skip=1; continue; }; rest+=("$a"); done
  for i in $(seq 1 "$PARALLEL"); do "$0" "${rest[@]}" > >(sed "s/^/[vm$i] /") 2>&1 & sleep 5; done; wait; exit 0
fi
log() { printf '%s %s\n' "$(date -u +%H:%M:%SZ)" "$*"; }
START=$(date +%s); DEADLINE=$((START + CAP_MIN * 60))
RUN_ID="${GROUP_NAME#vitral-lane-}-$(date -u +%Y%m%d%H%M%S)-$RANDOM"
RG="rg-vitral-${RUN_ID}"
VM="vm-${RUN_ID}"
WORK=$(mktemp -d); chmod 700 "$WORK"; umask 077

GID=$(gh api "orgs/$ORG/actions/runner-groups" -q ".runner_groups[] | select(.name==\"$GROUP_NAME\") | .id")
[ -n "$GID" ] || { echo "runner group $GROUP_NAME not found (needs admin:org)" >&2; exit 1; }
gh api "orgs/$ORG/actions/runner-groups/$GID" -q '.selected_workflows[]' > "$WORK/base-workflows"
if [ "$GROUP_NAME" != vitral-lane-rtc ] && [ ! -s "$WORK/base-workflows" ]; then echo "group $GROUP_NAME has an empty workflow allow-list; refusing (would leave it empty)" >&2; exit 1; fi
ADDED=()

set_workflows() {  # base + added entries
  [ "$GROUP_NAME" = vitral-lane-rtc ] && return 0  # PR jobs can't be workflow-restricted (refs/pull/* rejected); safety = fresh single-use VM
  local args=()
  while read -r w; do [ -n "$w" ] && args+=(-f "selected_workflows[]=$w"); done < "$WORK/base-workflows"
  for w in "${ADDED[@]}"; do args+=(-f "selected_workflows[]=$w"); done
  [ ${#args[@]} -gt 0 ] || { echo "refusing to write an empty allow-list" >&2; return 1; }
  gh api -X PATCH "orgs/$ORG/actions/runner-groups/$GID" -F restricted_to_workflows=true "${args[@]}" >/dev/null
}

try_allow() {  # add an entry once its ref exists
  local w="$1" e
  for e in "${ADDED[@]}"; do [ "$e" = "$w" ] && return 0; done
  ADDED+=("$w")
  if set_workflows 2>/dev/null; then log "allowed $w"; else unset 'ADDED[-1]'; fi
}

wanted_entries() {
  local t
  for t in "${TAGS[@]}"; do
    case "$t" in
      host-agent-publish-v*) echo "$ORG/vitralai/.github/workflows/lean-terminal-release.yml@refs/tags/$t"
                             echo "$ORG/vitral-host-agent-releases/.github/workflows/sign-host-release.yml@refs/tags/$t" ;;
      host-agent-v*) echo "$ORG/vitralai/.github/workflows/host-agent-release.yml@refs/tags/$t" ;;
      *) echo "unsupported tag $t" >&2 ;;
    esac
  done
  for t in "${EXTRA[@]}"; do echo "$t"; done
}
allow_pending() { local w; while read -r w; do try_allow "$w"; done < <(wanted_entries); }

cleanup() {
  set +e
  log "cleanup: restoring the group's workflow list"
  ADDED=(); set_workflows
  log "cleanup: removing leftover runners of $RUN_ID"
  for id in $(gh api "orgs/$ORG/actions/runners" --paginate -q ".runners[] | select(.name | startswith(\"$RUN_ID\")) | .id"); do
    gh api -X DELETE "orgs/$ORG/actions/runners/$id" >/dev/null
  done
  if az group exists -n "$RG" 2>/dev/null | grep -q true; then
    log "cleanup: deleting resource group $RG (VM, disk, NIC, IP)"
    az group delete -n "$RG" --yes
  fi
  rm -rf "$WORK"
  log "cleanup done"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

allow_pending

MYIP=$(curl -fsS --max-time 10 https://api.ipify.org)
ssh-keygen -q -t ed25519 -N '' -f "$WORK/key"
cat > "$WORK/cloud-init.yaml" <<EOF
#cloud-config
package_update: true
packages: [git, jq, curl, unzip, zip, build-essential, python3-venv, python-is-python3, docker.io, docker-buildx]
runcmd:
  - usermod -aG docker azureuser
  - add-apt-repository -y ppa:git-core/ppa && apt-get install -y -qq git
  - mkdir -p -m 755 /etc/apt/keyrings && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg -o /etc/apt/keyrings/githubcli-archive-keyring.gpg && chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" > /etc/apt/sources.list.d/github-cli.list && apt-get update -qq && apt-get install -y -qq gh
  - mkdir -p /opt/hostedtoolcache && chown azureuser:azureuser /opt/hostedtoolcache
  - curl -fsSL https://aka.ms/InstallAzureCLIDeb | bash
  - mkdir -p /opt/r && cd /opt/r && curl -fsSL -o r.tgz https://github.com/actions/runner/releases/download/v${RUNNER_VERSION}/actions-runner-linux-x64-${RUNNER_VERSION}.tar.gz && tar xzf r.tgz && rm r.tgz && printf "AGENT_TOOLSDIRECTORY=/opt/hostedtoolcache\nLANG=C.UTF-8\n" > /opt/r/.env && chown -R azureuser:azureuser /opt/r
EOF

log "creating $RG / $VM ($SIZE, $LOCATION, stock Ubuntu 24.04)"
az group create -n "$RG" -l "$LOCATION" --tags purpose="$GROUP_NAME" run="$RUN_ID" -o none
IP=$(az vm create -g "$RG" -n "$VM" --image Ubuntu2404 --size "$SIZE" --admin-username azureuser \
      --ssh-key-values "$WORK/key.pub" --custom-data "$WORK/cloud-init.yaml" --public-ip-sku Standard \
      --nsg-rule NONE --tags purpose="$GROUP_NAME" run="$RUN_ID" --query publicIpAddress -o tsv)
NSG=$(az network nsg list -g "$RG" --query '[0].name' -o tsv)
az network nsg rule create -g "$RG" --nsg-name "$NSG" -n ssh-operator --priority 1000 \
  --source-address-prefixes "$MYIP/32" --destination-port-ranges 22 --access Allow --protocol Tcp -o none
SSH=(timeout 180 ssh -n -i "$WORK/key" -o IdentitiesOnly=yes -o IdentityAgent=none -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$WORK/known_hosts" -o ConnectTimeout=15 "azureuser@$IP")
for _ in $(seq 1 40); do "${SSH[@]}" 'cloud-init status --wait >/dev/null 2>&1; test -x /opt/r/run.sh' 2>/dev/null && break; sleep 15; done
"${SSH[@]}" 'test -x /opt/r/run.sh' || { echo "VM setup failed" >&2; exit 1; }
log "VM ready"

N=0
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
  allow_pending
  N=$((N + 1)); NAME="$RUN_ID-$N"
  gh api -X POST "orgs/$ORG/actions/runners/generate-jitconfig" -f name="$NAME" -F runner_group_id="$GID" \
     -f 'labels[]=self-hosted' -f 'labels[]=linux' -f 'labels[]=x64' -f "labels[]=$LABEL" -f work_folder=_work \
     -q .encoded_jit_config > "$WORK/jit"
  timeout 120 scp -q -i "$WORK/key" -o IdentitiesOnly=yes -o IdentityAgent=none -o UserKnownHostsFile="$WORK/known_hosts" "$WORK/jit" "azureuser@$IP:/opt/r/.jit"; rm -f "$WORK/jit"
  "${SSH[@]}" 'cd /opt/r && chmod 600 .jit && { setsid nohup sh -c "./run.sh --jitconfig \"\$(cat .jit)\"; rm -f .jit" & } >run-'"$N"'.log 2>&1 </dev/null; exit 0'
  log "runner $NAME waiting for a job"
  IDLE_SINCE=$(date +%s); RAN=0
  while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    sleep 15
    allow_pending
    BUSY=$(gh api "orgs/$ORG/actions/runners" --paginate -q ".runners[] | select(.name==\"$NAME\") | .busy" || true)
    [ "$BUSY" = "true" ] && RAN=1
    if ! "${SSH[@]}" 'pgrep -f [R]unner.Listener >/dev/null' 2>/dev/null; then
      "${SSH[@]}" "grep -q 'completed with result' /opt/r/run-$N.log" 2>/dev/null && RAN=1
      break
    fi
    if [ "$RAN" = 0 ] && [ $(( $(date +%s) - IDLE_SINCE )) -ge $((IDLE_MIN * 60)) ]; then
      log "no job for $IDLE_MIN min; stopping"; "${SSH[@]}" 'pkill -f [R]unner.Listener' || true; break 2
    fi
  done
  [ "$RAN" = 1 ] && log "runner $NAME finished its job"
done
[ "$(date +%s)" -ge "$DEADLINE" ] && log "hard cap of $CAP_MIN min reached"
log "done after $(( ($(date +%s) - START) / 60 )) min, $((N)) runner(s) used"
