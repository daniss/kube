PYTHON ?= python3
VENV := $(CURDIR)/.venv
export PATH := $(VENV)/bin:$(PATH)
INVENTORY ?= inventories/cluster/hosts.yml
ENROLL_LIMIT ?= k3s_cluster
EXAMPLE := inventories/cluster/hosts.example.yml
ANSIBLE := ansible-playbook -i "$(INVENTORY)"

.PHONY: setup verify inventory ping preflight enroll deploy bootstrap tailscale check observe smoke-local
setup:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/python -m pip install -r requirements.txt
	ansible-galaxy collection install -r collections/requirements.yml -p .ansible/collections --no-deps

verify:
	ansible --version
	ansible-navigator --version
	ansible-playbook -i "$(EXAMPLE)" --syntax-check playbooks/site.yml
	ansible-playbook -i "$(EXAMPLE)" --syntax-check playbooks/tailscale-enroll.yml
	$(VENV)/bin/python -m unittest discover -s tests -v

smoke-local:
	ansible-playbook -i inventories/local.yml playbooks/smoke.yml

inventory:
	ansible-inventory -i "$(INVENTORY)" --graph

ping: preflight
	ansible -i "$(INVENTORY)" k3s_cluster -m ansible.builtin.ping

preflight:
	test -f "$(INVENTORY)"
	$(VENV)/bin/python scripts/validate_inventory.py "$(INVENTORY)"

# First login uses explicitly restricted SSH, not the as-yet-unassigned tailnet IP.
enroll:
	test -f "$(INVENTORY)"
	$(VENV)/bin/python scripts/validate_inventory.py "$(INVENTORY)" --enrollment-only
	$(ANSIBLE) playbooks/tailscale-enroll.yml --limit "localhost,$(ENROLL_LIMIT)" -e enrollment_only=true -e tailscale_ssh_enabled=false

deploy: preflight
	$(ANSIBLE) playbooks/site.yml

bootstrap: preflight
	$(ANSIBLE) playbooks/argocd.yml

tailscale: preflight
	$(ANSIBLE) playbooks/tailscale.yml

# Offline validation only (upstream check mode is unsafe/incomplete on fresh hosts).
check: preflight
	$(ANSIBLE) --syntax-check playbooks/site.yml

# Read-only live validation; explicit context mandatory.
observe:
	test -n "$(CONTEXT)"
	kubectl --context "$(CONTEXT)" get nodes -o wide
	kubectl --context "$(CONTEXT)" get gateway -n kube-system traefik-gateway
	kubectl --context "$(CONTEXT)" get deployment,statefulset -n argocd
